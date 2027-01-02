# Rules set before the test: Peer Sympathy and Echo (two ideas seen on swingedge.info)

Written 2 January 2027, before any return after a real signal was computed. Only counts, self-tests, match quality
and runs on stand-in shares or returns dealt at random (`placebo.txt`, `plant-1.txt`, `dry.txt`) were looked at.
Scripts: `research/out/swingedge-ideas-20270102/`. The owner approved these two named tests on 2 January, an exception to the January pause.

**Decision it improves:** whether to buy a share for two days to one week because another share in its sector has just jumped (Peer Sympathy), or because its last ten days look like
earlier stretches of its own past that were followed by a rise (Echo). Short term.
**Who reads it:** the owner, "Already tested" in `.claude/rules/measurement.md`, and the wording of the Signals page (`src/components/DailySignals.tsx:751`), which tells users that
shares of a sector "often move in sympathy within 1-2 sessions" and to "front-run that rotation". Nothing in production scores on either idea.

## Why
- **Peer Sympathy.** News about one company may reach related companies late. Against that, prices of liquid shares adjust the same day, and the closest thing tested here, sector-relative
  reversal plus delivery, failed as registered (+0.15% over 5 sessions, t 1.7). Expected: little or nothing after costs.
- **Echo.** If price shapes repeat, what followed the closest past shapes should say something. Chart patterns have failed here before. Expected: nothing.

SwingEdge cannot test either: it keeps 7 scan days of Peer Sympathy, and Echo shows 7 or 8 past cases a share. It does not publish its thresholds. Those below are ours, set from the one worked example
on its page (leader up 6.1%, 60-day correlation 0.46) and its description. This is a test of the idea, not of its exact list. No earlier test of either was found in `measurement.md`, `docs/measurement-history.md`,
the ledger, the session log, `docs/audits` or `research/out`.

## Data
- NSE daily files, 1 October 2010 to 24 December 2026 (4,012 sessions, 2,790 shares, companies that no longer trade included, funds removed, seven more funds the panel's filter missed removed here, recorded splits applied): the panel of the
  31 December studies. Not our live price table, and not SwingEdge's prices.
- A share counts on a day when its 20-session median traded value is Rs 5 crore or more, its price Rs 15 or more, and it has the history the comparison needs.
- **Sector labels are today's** (`nse_stocks`, 13 sectors). Labelled shares cover 68% of liquid share-days in 2011, 81% in 2017 and 99% in 2025; the missing ones are dead companies, companies filed under an older name, and a few new listings (68 of the 623 unlabelled shares still trade).
  Peer Sympathy therefore compares labelled shares only with labelled shares, and a version that needs no label is printed beside it.
- Fingerprints (SHA-256): `inputs.sha256`.

## Signals, known on the evening of day t
- **Peer Sympathy:** a share that closed up 1% or less, falls included, in a sector where another counted share closed up 5% or more, when the two had a daily-return correlation of 0.40 or more over the
  60 sessions ending the day before.
- **Echo:** compare the share's last 10 daily returns with every 10-day stretch of its own last 750 sessions that shares no day with them (250 stretches or more needed). Take the 8 closest
  by correlation, at least 10 sessions apart. The forecast is the average 5-session return that followed. Every fifth session, the tenth of shares with the highest forecast are the signals.

## Rules
- Buy at the next open, sell at the open 2 or 5 sessions later. No purchase on a day locked at one price above the last close. Returns limited to -40% and +60%; the unlimited figure is printed beside it.
- **Does the signal add anything?** The share's return less the average of its 20 most similar shares that day, on day, 5-session and 126-session return, 20-session volatility, traded value and
  60-session correlation with the market. For Peer Sympathy they come from labelled shares that also closed up 1% or less without a matching leader; for Echo from the other nine tenths.
  A signal whose 20 matches differ too much on average (more than 0.10 of the rank scale on market correlation, 0.15 on volatility, 0.25 on the rest) has no fair comparison and is left out
  of this measure: about half of the Peer Sympathy signals, mostly the ones that move most with the market, and a quarter of the Echo ones.
- **Does it pay?** Every signal's return less the average counted share, less 0.50%. All signals count here, on the same days.
- One average a day; days with under 3 fairly matched signals or 60 comparison shares are left out (1,377 of 3,730 for Peer Sympathy, mostly early years). p-values from
  `signal_eval.calibrated_nw`, which allows for overlapping windows.
- **Three tests**, both directions, Holm at 5%: **P2** Peer Sympathy 2 sessions (the page's claim), **P5** Peer Sympathy 5 sessions, **E5** Echo 5 sessions.

A test is **good** when it passes Holm, has the same sign to 2018 and from 2019, has the same sign against the average counted share, and at most 2.5% of 1,000 draws of similar shares on the same
days do as well. Then:
- **PASS (buy):** the gain over the average counted share, less 0.50%, is above zero with a t of 1.96 or more. Otherwise a good rise is RISES, DOES NOT PAY.
- **PASS (avoid):** a fall of 0.30% or more. Smaller: FALLS, TOO LITTLE TO MATTER.
- Anything else is **FAIL, not proven**. Under 20 separate windows is LOW-DATA. If the draws average more than 0.10% from zero the test is VOID.

One run. No other threshold, length or group afterwards to rescue a fail. A pass earns a forward test, not a warning on a page or a change of score.
**What happens to the Signals page:** its three sympathy claims (title, subtitle, footnote) are removed whatever the result, as the owner approved (PR 355). Only a PASS (buy) in P2 or P5
could bring such wording back, after a forward test.

## Printed, but cannot pass
1, 2, 5, 10 and 20 sessions; by year; shares trading Rs 50 crore a day or more; Peer Sympathy with the finer industry label, and with no label at a correlation of 0.50; Echo's rank correlation with what followed; and Echo with 8 random past
stretches in place of the closest ones, which shows how much of Echo is only the share's own average.

## Checks done before the real run
- `selftest.py`: scrambling every price after day t leaves both signals unchanged on three days; on those days every laggard, picked or not, and five Echo forecasts agree with a plain re-count
  (a margin of 0.03 around the 0.40 correlation is allowed, because a missing day counts as zero in the code).
- `balance.py`: a first version matched badly on correlation with the market (gap 0.09 of the rank scale, in favour of the signals). Weights and the limits above were added before any return
  was read; the largest gap is now 0.02.
- Similar shares in place of the real signals: all three FAIL (+0.004%, -0.018%, +0.067%; t 0.2, -0.5, 1.2). A planted rise of 1.0% gives PASS (buy) in all three.
- The real signals with each day's returns dealt at random among the shares: all three FAIL (-0.002%, +0.029%, +0.010%; t -0.1, 0.8, 0.2), every printed line near zero.
- At best, an effect of about 0.05% (P2), 0.08% (P5) and 0.11% (E5) would be found half the time. Real signals bunch in a few sectors, so the true figures are higher. All are far below
  the 0.50% cost: a small real effect can pass Holm and still be worthless, and the cost rule decides.

## Known limits
Our thresholds, not SwingEdge's. Labels are today's. Price returns without dividends. A suspended share is sold at its last close.
