# Would a replacement model have beaten today's score on past days? (rules written 30 December 2026, AF-20261230-27)

Written and committed before any real result of this comparison was seen. Read so far: counts, how closely the stand-in copies the
published score, and two dry runs on shuffled returns (`placebo.txt`, `placebo-planted.txt`).

**Question.** The owner asked on 30 December: waiting until mid 2027 for the live test is hard; can we test earlier whether a model has improved?
Yes, by letting both rank the same past days. This is that test. It uses no new table, job or page and changes no live weight.

**Decision it serves.** Whether a replacement is worth putting in front of the owner now, for the 5-session horizon (and 20 sessions as a reference).

## The two sides
- **Today's score:** `unified_score` as really published. The list filed under session D is the last one made between 16:00 on D and 09:00 on the next
  session. The formula changed inside this period (deep-learning part paused 13 September, breakout part removed 26 October, ML flat since November),
  so today's formula (confluence and technical, regime weights, ML muted) is also applied to the same stored parts and shown beside it.
- **Replacement:** one gradient-boosted tree model on 44 inputs known at the close of D (price, volume, delivery, futures, options, insider
  purchases, results). Its settings are those of `research/out/edge-diagnosis-20261228/deciles.py`; nothing was tuned here.
- **Reference:** calm stocks first (low 20-day volatility), because much of any ranking skill here is known to be that.
- **Stand-in for 2023 to July 2026,** when today's score did not exist: a copy that learns to reproduce **today's formula** from the same 44 inputs and
  never sees a return. Trained on the first half of the lists it agrees 0.82 in rank with the later ones but shares only 34% of the top 50. So it can
  speak for the order, not for the exact top 50. A noisy copy also loses some of the real skill, which **favours the replacement** in "better order".
  The CHECK block shows how much is lost, on lists the copy was not fitted on.

## The trade
Stocks with Rs 5 crore or more of median daily value on D. Bought at the open of the next session, sold at the close 5 (or 20) sessions after D. A stock
locked at its limit at that open is left out. Cost: about 0.32% a round trip, charged on the names that change. Top 50 against the average stock of the same day.

## Tests
1. **The score as published**, every list from 10 August 2026, model trained only on returns that had ended before that date. About 17 independent
   periods, so it is LOW-DATA by our own rule. It is used only to check that the direction agrees.
2. **The stand-in, 5 sessions, 2023 to July 2026**, non-overlapping, model refitted each January on earlier years only. **This test decides.**
3. The same at 20 sessions, for reference.

## What counts
Each line needs a mean above 0, p below 0.025 (two deciding claims) and both halves above 0.
- **Better order:** daily rank IC of the replacement minus that of today's score.
- **Worth buying:** the replacement's top 50 after costs above the average stock, and above 0 on its own. No stand-in is involved.
- Top 50 new minus old is printed as a reference only, because the stand-in does not hold the same top 50.

**A live trial of the replacement is proposed to the owner only if** Test 2 passes both "better order" and "worth buying", Test 1's IC difference is above 0,
and the stand-in agrees at least 0.60 in rank. If only "better order" passes, the finding is "ranks better, earns nothing more", and nothing is replaced.
The frozen live tests (AF-20261227-25, AF-20261103-12) go on either way. Test 1 covers dates before theirs or uses a different model, so it is not an early look at them.

## What this cannot show
- These years are not untouched: the same model family was already read on 2023 to 2026 (IC +0.082 at 3 sessions, best tenth about zero after costs,
  28 December). Only the comparison with today's score is new. A pass is a reason to run it live beside the score, not proof.
- The stand-in follows only the part of the score that comes from these inputs. Fundamentals, news and vendor scores in the real score are missed.
- The price panel keeps stocks that traded well at some time in 2021 to 2026, which favours survivors equally on both sides.

---

# Results (added after the run, 2026-12-30)

One run, `research/out/replacement-model-20261230/output.txt`, on the committed script (`aed9214e`). Rules above unchanged.

| | Today's score | Replacement | Calm stocks | Replacement minus today's score |
|---|---|---|---|---|
| **Test 2, 2023 to July 2026, 177 periods of 5 sessions:** rank IC | +0.011 | +0.072 | +0.042 | **+0.061, t 6.2, PASS** (better in each of the 4 years) |
| top 50 over the average stock, after costs | -0.17% | **+0.04%, t 0.4, FAIL** | -0.14% | +0.22%, t 1.7 |
| worst fifth against the average stock, before costs | -0.10% | -0.29% | -0.05% | |
| **Test 1, the score as published, August to December 2026 (17 periods):** rank IC | +0.056 | +0.096 | +0.051 | +0.040, t 2.0 (p 0.13), same direction |
| top 50 over the average stock, after costs | +0.29% | +0.37% | +0.07% | +0.09%, t 0.3 |
| **Test 3, 20 sessions, 43 periods:** rank IC | +0.028 | +0.064 | +0.035 | +0.036, t 1.9 |
| top 50 over the average stock, after costs | +0.06% | +0.51%, t 1.5 | -0.72% | +0.45%, t 0.9 |

**Frozen verdict: "better order" passes, "worth buying" fails. NO REPLACEMENT.** It ranks better and earns nothing proven.

On the 36 later lists that the stand-in was not fitted on, it read IC +0.063 against +0.055 for the formula it copies, so the copy did not lose skill there (7 periods, LOW-DATA).

## Judgement, written after the result, not part of the verdict
- Today's score orders stocks worse than simply putting calm stocks first in 2023 to July 2026 (+0.011 against +0.042). The live period (+0.056) was kinder to it.
- The skill of the replacement is mostly in naming the losers. That helps a buyer skip stocks; it does not pay for buying the top ones.
- The best case for a live trial is 20 sessions (+0.51% after costs, both halves above 0), but t 1.5 is not proof and it was a reference line, not a deciding one.

## How long would the running live test of the ML part need?
Arithmetic from the earlier replay (AF-20261227-25: IC difference +0.0065, t 0.97 over 82 dates): if that is the true size, 100 sessions give t of about 1.1.
Reaching its bar of 2.6 would take about 590 sessions. So mid 2027 would most likely say "not proven" too. The frozen rule is unchanged.
