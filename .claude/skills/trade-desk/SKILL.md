---
name: trade-desk
description: Run the daily Indian-market trading loop against this platform's own data — pre-market candidate generation from the platform's one historically-measured setup (currently UNPROVEN in the 2026 tape), position sizing, entry/exit rules, and a graded trade journal. Use when asked "what should I trade/buy today", "give me a trade plan", "how much should I size this", "is this a good entry", "should I buy X", "grade my trades", or anything about actually putting money into NSE/BSE names based on this system.
---

# Trade desk — the daily loop

This skill turns the platform into a trading process. It exists because the platform emits
a lot of Buy/Sell calls and almost none of them have a measured edge — so the hard part of
trading here is not finding candidates, it is refusing the ones that will lose money.

**Read `.claude/rules/measurement.md` before doing anything in this file.** Every number
below is sourced from it. If you are about to say a setup works, that file is where the
claim has to come from, and `references/edge-inventory.md` next to this file is the
one-page distillation of what is tradeable and what is already dead.

Activate `backend-python/venv` before running the Python examples below
(`source backend-python/venv/bin/activate` on macOS/Linux, or
`backend-python\venv\Scripts\Activate.ps1` in PowerShell). Do not use system Python.

**Load the `trade_desk_skill` memory entry before generating a trade plan.** Per `CLAUDE.md`'s
memory-index rule — it accumulates things worth not rediscovering session to session: known
execution-drag figures, any change to `EXPECTED_EXCESS_PCT`/`EXPECTED_T` since a
`factor_backtest.py` re-run, and gotchas in the storage layer. If a session has no filesystem
access to the Windows memory path (a cloud/headless run), it won't be loadable — say so rather
than silently skipping it.

## The honest prior — state this to the user once per session, then stop repeating it

- **One setup on this platform ever cleared a real measurement review, and it no longer
  clears it in the current tape**: the tier-1 capitulation triple
  (`screener_combo_finder.py --tier1`). Over its full history it is still positive
  (+0.47%/day excess at the current 0.183% intraday cost, t 3.32), but the 2026-10-27
  re-check broke it three ways: **2026 YTD is negative** (−0.14%/day, median −0.59%,
  win 38%, 68 signal-days), **out-of-sample since 2026-08-21 is negative** (−0.02%/day),
  and **at ADTV ≥ ₹25cr the edge is zero over the whole history** (+0.01%/day, t 0.04;
  every year 2023-2026 negative). The excess is also mostly the falling universe it is measured against: **long-only after a 0.30% round trip it is +0.16%/day, t 1.08, and the harness now says NO PROVEN EDGE** (AF-20261126-13). **Treat it as UNPROVEN and say so before sizing any
  trade on it** (AF-20261026-73). `references/edge-inventory.md` is the source of truth
  for these numbers — re-read it rather than quoting this paragraph.
- **Nothing else here does.** `unified_score` 5d rank IC ≈ 0.0001 (t=0.02). Zero of 26
  backtested factors are positive and significant. 14 of 23 `feature_store` columns are
  significantly *negative*. Screener bullish consensus is significantly negative and its
  sentiment labels are inverted. The canonical ranker has ~2 gradeable pre-market dates and
  is not yet gradeable at all.
- **So: the app's own Buy/Sell/Strong Sell labels are not trade instructions.** Treat them
  as context, never as a reason to enter. Refusing to trade them is the single highest-value
  thing this skill does.

Do not promise, project, or imply large or guaranteed profits. If the user asks for that
directly, give them the measured expectancy and its confidence interval (below) instead —
that is the real answer, and it is a good one.

## Phase 1 — Gate on data freshness (do this first, every time)

A stale DB produces a confident, wrong candidate list. Check before generating anything:

```bash
cd src/server
python -c "
from db_compat import read_df
print(read_df('SELECT MAX(date) AS last_bar, COUNT(*) AS rows FROM stock_ohlcv WHERE date = (SELECT MAX(date) FROM stock_ohlcv)'))
print(read_df('SELECT MAX(datetime) AS last_intraday FROM intraday_ohlcv'))
"
```

- `stock_ohlcv`'s max date must be the **last completed trading session**. Use
  `as_of.logical_trading_date()` / `as_of.trading_days_back()` to reason about this —
  never hand-roll "yesterday", and never `date.today()` (Monday reads Friday as 3 days
  stale; both are documented recurring bugs).
- If the last bar is older than one trading day: **no candidates today.** Say so and stop.
  Do not generate a list off stale data and caveat it — the caveat gets dropped, the list
  gets traded.

## Phase 2 — Generate candidates from the measured setup

The setup fires on session **D** and is traded on session **D+1**. Getting this backwards
is the easiest way to destroy the edge, so be explicit about which date each candidate
belongs to.

**Signal condition, all three required together** (any one alone is noise or negative —
`gap_down` alone is t=−3.54 net of costs):

| Flag | Meaning |
|---|---|
| `gap_down` | opened ≤ −2% vs prior close |
| `open_eq_low` | opened within 0.1% of the day's low, and the day had ≥0.5% real range |
| `top_loser` | in the bottom 5% of the universe by that day's return |

Plus the tradeability floors: ADTV ≥ ₹5cr, price ≥ ₹20, `is_suspect = 0`.

**To get last session's signals (today's trade list):**

```bash
cd src/server && python live_capitulation_screener.py --dry-run
```

That scans *today's running session* — its matches are candidates for **tomorrow**. For
names to trade **today**, you want yesterday's completed bars; derive them with
`screener_combo_finder.compute_tier1_precursors(ohlcv)` filtered to the last completed
date, reusing that function rather than re-deriving the flags (the thresholds live in one
place on purpose, so a retune moves the live scan and the backtest that validated it
together).

Expect **~1.5 names on a signal day, and signals on roughly 1 day in 3**. A list of 20
"capitulation" names means the filter is wrong — check it before trading it.

## Phase 3 — Size it

The setup's apparent +0.47%/day excess over its full history came largely from a universe that fell ~0.18% on signal days; **long-only after a 0.30% round trip it is +0.16%/day (t 1.08) and 2026 YTD is -0.47%/day (t -1.79) — `NO PROVEN EDGE`** (AF-20261126-13; see the honest prior). Even the old full-history figure was smaller than a single sloppy fill, which argues for not trading it, or sizing at the absolute minimum if you still choose to.

- **Risk a fixed fraction, not a fixed conviction.** ≤1% of trading capital at risk per
  trade is the standard bar and there is nothing here that justifies more — this is one
  setup, t=3.6, on one platform's data.
- **This is an intraday hold, so your stop is time, not price.** The measured construct
  exits at the close regardless. If you also want a hard stop, put it below the signal
  day's low, and know that you are then trading something slightly different from what
  was measured.
- **Cap single-name exposure.** ~1.5 names/day means concentration is structural; the
  measured result is a basket average, and one name is a much wider distribution than the
  basket t-stat suggests.
- **The figure is an *excess* return, not an absolute one.** Absolute P&L = that day's
  market move + the excess. Unhedged, most of your day-to-day variance is uncompensated
  market beta. Say this plainly — it is the most commonly misread number in the result.

**Expectancy, stated honestly** (derive it in front of the user, don't assert it):
on the full history vs the equal-weight universe at 0.183% cost, SE = 0.47/3.32 = 0.142%
(95% CI **[0.19%, 0.75%]**), **but long-only after 0.30% round-trip cost it is +0.16%/day
(t 1.08, `NO PROVEN EDGE`)**. **Do not annualize either figure.** The condition that
projection needs — that the edge holds out of sample and long-only — fails: 2026 YTD
(-0.47%/day, t -1.79) and the out-of-sample window since 2026-08-21 are negative, and
the liquid half of the universe (ADTV ≥ ₹25cr) shows no edge at all. State the long-only
and 2026 figures plainly, and let the user decide.

## Phase 4 — Execute to the measured convention

| | Rule |
|---|---|
| Entry | **market open on D+1**. The result is an open→close return; entering mid-morning is not the tested trade. |
| Exit | **that same session's close.** No overnight hold. No "letting it run". |
| Direction | **long.** This is a bounce off a panic day, not a short. |
| Overrides | none. Discretionary filtering of a 1.5-name/day list is how a t=3.6 becomes noise. |

If the user cannot trade the open, tell them the setup does not fit their schedule rather
than adapting it — the entry timing *is* the edge here.

## Phase 5 — Log every trade, including the ones that lose

```bash
cd src/server
python trade_journal.py log --symbol PRECWIRE --signal-date 2026-08-12 \
    --trade-date 2026-08-13 --qty 100 --entry 61.40 --exit 62.85
```

Log at entry even if you don't yet know the exit; `grade` fills the rest. Skipping the
losers is the fastest way to build a journal that lies to you.

**Storage.** The `trade_journal` Postgres table (migration `1787000000000`) is the record —
`log` writes there directly whenever the DB is reachable. If it isn't (no tunnel to `:5433`,
logging from a laptop), the row goes to an offline JSONL file instead
(`$TRADE_JOURNAL_PATH`, default `<repo>/trade_journal.jsonl`, gitignored) and `log`/`report`
say so explicitly. Run `python trade_journal.py sync` once reconnected to push offline rows
into the table — it's idempotent (keyed on the trade's own id), so re-running it is always
safe. `grade`/`report` read across both stores automatically, so nothing is invisible in the
meantime; `sync` just moves the offline rows into the record everyone else can see.

## Phase 6 — Grade, weekly

```bash
cd src/server
python trade_journal.py grade      # fills benchmark + excess from settled OHLCV
python trade_journal.py report     # per-date stats, execution drag, verdict
```

`report` gives two rows that matter:

- **model** — what the setup earned on paper (OHLCV open→close, benchmark-subtracted).
- **realized** — what your actual fills earned, same benchmark.

**The gap between them is your slippage, and it is the number to watch.** On the 2026-11-26
re-check, long-only net expectancy is +0.16%/day (t 1.08, `NO PROVEN EDGE`), smaller than
a single sloppy fill. If your drag is 0.6%, execution alone will bury any marginal setup —
fix fills or trade more liquid names; do not conclude the setup is dead from slippage alone.

`report` refuses a verdict below ~40 trade dates. Respect that. Five green trades is what
makes people size up, and it is statistically indistinguishable from nothing.
Below that floor the honest label is LOW-DATA, not "the setup failed". Name the independent trade
dates behind any verdict you quote.

**Check the benchmark before trusting the excess.** The grading benchmark must give about zero for
a group picked with no information: an equal-size random set of same-liquidity names on the same
dates. Compare mean to mean and match the liquidity tier. Against an all-universe median, every
liquid bucket once showed ~+27 bps from liquidity alone.

**Kill switch:** if the 95% CI upper bound on realized excess is below zero, stop trading
the setup and diagnose. `report` prints this as `STOP`.

## What to say when asked "should I buy X?"

Answer the question, honestly, in this order:

1. **Does X match the measured setup right now?** If yes, say so with the three flags. If
   no, say it does not — that is the answer, not a prelude to finding another reason.
2. **What does the platform say, and what is that worth?** You can report
   `unified_recommendations` / `quant_scores` as context, but state their measured value:
   ranker IC ≈ 0, not yet gradeable. Do not launder a zero-IC score into a recommendation.
3. **Never substitute a story for a signal.** "Good fundamentals, oversold RSI, positive
   news" is exactly the reasoning this platform has already measured and found negative —
   `stoch_d` t=−9.28, `williams_r` t=−9.02, oversold-family all significantly negative,
   next-day news sentiment −0.03.

If nothing matches, the correct output is **"no trade today."** That is a successful run
of this skill, not a failed one.

## Boundaries

- This is decision support against measured evidence, not personalized investment advice,
  and it carries real risk of loss. Say so once, when the user first asks for a trade plan.
- Never place orders, never touch a broker API, never move money. Produce the plan; the
  user executes it.
- Do not add a new "final" score, signal table, or ranking to support a trade idea — see
  `.claude/rules/scoring-authority.md`. If a new setup looks promising, it goes through
  `factor_backtest.py` / `screener_combo_finder.py` and into `measurement.md` *before* it
  is traded, not after.
