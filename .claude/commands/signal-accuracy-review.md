---
description: Reverse-engineer real market movers against what the system predicted, and report what it missed
disable-model-invocation: true
---

# Signal Accuracy Review

Grade the system against what the market actually did. **Not** against its own reported metrics — this codebase's entire incident history is proxies that looked fine while the real outcome was wrong.

Read `.claude/rules/measurement.md` first. It carries the panel spec and the list of factors already tested, so you don't spend a day re-deriving that `insider_net` is null.

## 1. Ground truth first

Pull what actually moved, from `stock_ohlcv` (never from a screener's own claim about itself):

- top gainers / losers over 1d, 5d, 21d
- fresh 52-week highs and lows
- gap-ups and gap-downs vs prior close
- volume shockers (vs the symbol's own 20d average, not an absolute threshold)

Filter `is_suspect = 1` and apply the Rs 5 cr daily-value floor (`measurement.md`'s primary universe; show a lower floor only as a labelled second cut). A +127,900% bar is in this table and has produced a phantom edge before.

## 2. What did we say beforehand?

For each mover, pull the system's **pre-move** call — a snapshot generated before the declared executable entry:

- `unified_recommendations_history` (classification, conviction, `generated_at`)
- `unified_signals`, `intraday_recommendations`
- `high_flyer_candidates` (yesterday's watchlist)

**`computed_at` is a logical session, not an availability timestamp.** The current table is mutable;
use the frozen history batch selected by `high_flyer_retrospective._load_prior_batch`, retain its
exact `generated_at`, and require generation before the evaluated session's 09:15 IST open.
The logical session may equal the day being evaluated. A later run for the same session is not
a pre-move forecast. Missing history is unverified timing, not a verified zero-recall batch.

**Technical EOD signals describe the completed bar, not a forecast for that bar's open.**
Use the next exchange trading session's open, not a calendar-day offset. Preserve each source's
declared entry convention, but always require its actual creation/availability before that entry:
late retries and backfills invalidate the assumption that every technical row arrived the same
evening. Do not extrapolate historical scheduling observations into a provenance exemption.
See `.claude/rules/measurement.md` for the dated source-specific measurements.

## 3. Classify every miss

Keep intentional abstention separate from missing coverage:

| Bucket | Meaning |
|---|---|
| **Not flagged** | absent from every list — check whether it was *excluded* (universe filter, quality gate; the RL gate has been advisory only since October 2026) rather than merely unranked |
| **Wrong direction** | rated Sell and rallied, or rated Buy and fell — the sharpest failure, and the one plain recall hides |
| **Correctly flagged** | it worked; note which engine caught it |
| **Hold** | an explicit stand-aside call, not missing coverage |

Unsupported labels are a separate data-integrity bucket, never Hold. Include both strong tiers
in directional mappings and require all buckets to sum to the evaluated population.

For anything in the first bucket, trace *where* the symbol dropped out by walking the actual pipeline. A plausible-sounding cause from reading code is a hypothesis, not a finding, until traced end to end. Both times this was skipped, the first-pass explanation turned out to be wrong.

## 4. Report

Report per-date, then average. **Never pooled** — pooling has flipped or inflated a conclusion three separate times in this repo.

State plainly, as an explicit percentage breakdown across all buckets from step 3 (not just a
single "hit rate"), per date and then averaged:
- **% matched** — correctly flagged, direction agreed with what the market did
- **% opposite** — wrong-direction (rated Sell and rallied, or Buy and fell)
- **% not flagged** — absent from every list
- **% Hold**, and unsupported-label counts if present
- the raw counts and date count behind each percentage — a percentage with n<20 is decoration, say so
- whether the sample is large enough to mean anything (over ~39 ranker dates, mostly it isn't)
- named examples with their traced cause, especially every "opposite" one — that bucket is the one plain recall hides

Reconcile displayed Buy counts to the stored precision denominator, not every history row.
Compare close-to-close and open-to-close returns on the same observed-entry cohort; compound
the gap per stock. A mean conditioned on stocks that subsequently flew is gross and selected,
not the executable return of all Buy calls. An unmatched-universe uniform-label reference is
not a chance test or evidence of underperformance. Changing the historical ex-post price floor
requires the versioned matched-cohort measurement in AF-20261030-09.

## 5. The thing to expect

Every one of these reviews so far has found **plumbing defects, not missing factors** — NaN-scored rows carrying real Buy labels, a gate excluding 54% of the universe on noise, a day-level/run-level train-serve skew, a saturated model. Not once has the conclusion been "we should have weighted earnings higher."

So look for bugs first. If you find yourself concluding "we need another data source," check that against the tested-and-failed table in `.claude/rules/measurement.md` before proposing it.

Anything durable goes into the matching `.claude/rules/bugs-*.md` area file (`recurring-bugs.md` is the index), not just the session log.
