# Rules set before the test: a jump in delivered shares, by the direction of the price

Written 2 January 2027, before any return after a real signal was computed. Only counts, match quality, self-tests and runs on stand-in shares or returns
dealt at random were looked at (`research/out/delivery-jump-20270102/`). The owner approved this named test on 2 January, an exception to the January pause (AF-20270102-15).

**Decision it improves:** whether to buy or avoid a share for about a week because many more of its shares than usual were delivered that day. Short term.
**Who reads it:** the owner, "Already tested" in `.claude/rules/measurement.md`, and the wording of the delivery line beside the ten stocks (`src/components/v1/tradeFactLines.ts`, AF-20270102-14).

## Why
Delivered shares are those a buyer kept past the day. The idea: a delivery jump on a sharp rise is buying that lasts, on a sharp fall it is holders leaving or a large buyer stepping in, and on a quiet day it is
somebody building or leaving a position without moving the price. Against it: delivery percentage and its trend were tested and do not pay. Expected: little or nothing after costs.

**Earlier looks at part of this.** `delivery_spike` and `delivery_trend` were dead as ranking factors (t -1.08 and -1.43). On 28 December a search over all pairs and triples of 28 signs in 2021-2026 included
"delivery percentage 10 points above normal" together with a 3% rise or fall, held 3 sessions; no buy rule passed. None used the number of delivered shares, a quiet-day group or 2011-2020.
So **2011-2020 are unseen years for this question and 2021-2026 are partly seen**; the two are reported apart and must agree.

## Data
- Prices and volume: the panel of the 31 December studies (NSE daily files, companies that no longer trade included, funds removed, recorded splits applied), to 24 December 2026.
- Delivery: NSE's security-wise delivery files for 2011-2020 and its daily file since 2021. Ordinary (EQ) series only, because every trade in the BE series is delivered. Known on 100% of liquid
  share-days in every year (`join.txt`). Traded shares in the two sources keep the same scale from one day to the next on 99.45% of share-days; recorded splits and corrections explain such breaks.
- A share counts when its 20-session median traded value is Rs 5 crore or more, its price Rs 15 or more, and it has the history the comparison needs.
- NSE publishes the file in the evening. Fingerprints (SHA-256): `inputs.sha256`.

## Signal, known on the evening of day t
Delivered shares on day t are **3 times or more** the average of the 5 sessions before, all five present. (5 times, StockEdge's usual size, gives under 100 usable days a year before 2017; it is printed for reference.)
Three groups by the day's move less the average counted share's move: **up** 3 points or more, **down** 3 points or more, **flat** within 1 point. Moves between 1 and 3 points are left out.

## Rules
- Buy at the next open, sell at the open 5 sessions later. No purchase on a day locked at one price above the last close. Returns limited to -40% and +60%; the unlimited figure is printed beside it.
- Every return is less the average counted share's over the same sessions.
- **Does delivery add anything?** Less the average of the 20 most similar shares that made the same kind of move **without** a delivery jump (under 2 times; 2 to 3 times is left out of both sides). Similar in the
  day's move in points, 5- and 126-session return, volatility, traded value and correlation with the market. Sharp moves are rare on one day, so for up and down the similar shares come from that day and the
  60 sessions before; for flat, that day and the 5 before. Never the same share. A signal whose 20 matches differ too much on average (0.5 points on the day's move, 0.15 to 0.25 of the rank scale on the rest) is left out of this measure.
- **Does it pay?** Every signal, matched or not, less the average counted share, less 0.50%.
- One average a day. p-values from `signal_eval.calibrated_nw`, and never smaller than the one the t-value gives after division by 1.12 (up) or 1.06 (down): days share comparison shares, and 200 deals of random
  returns showed the t that much too wide (`shuffles.txt`).
- **Three tests**, both directions, Holm at 5%.

A test is **good** when it passes Holm, has the same sign in 2011-2020 and 2021-2026, the same sign against the average counted share, and at most 2.5% of 1,000 draws of a similar share in the signal's place do as well. Then:
- **PASS (buy):** the gain over the average counted share, less 0.50%, is above zero with a t of 1.96 or more. Otherwise a good rise is RISES, DOES NOT PAY.
- **PASS (avoid):** a fall of 0.30% or more. Smaller: FALLS, TOO LITTLE TO MATTER.
- Anything else is **FAIL, not proven**. Under 20 separate windows is LOW-DATA.

One run. No other threshold, length or group afterwards to rescue a fail. A pass earns a forward test and a dated ledger row, not a score. Whatever the result, the line beside the ten stocks stays information,
in a neutral colour; only a PASS (avoid) could turn it into a caution, with the owner's yes.

## Printed, but cannot pass
Whether the groups differ from each other on the same days; 1, 2, 10 and 20 sessions; by year; shares trading Rs 50 crore a day or more; 5 times or more; and **3 times the usual volume without a delivery jump**,
measured the same way. A delivery jump nearly always comes with high volume, so if that last group moves alike, the finding is about volume and not delivery.

## Checks done before the real run
- `selftest.py`: on four days every signal agrees with a plain re-count, and scrambling all later days changes no signal and no input.
- Match quality (`balance.txt`): 62-70% of up, 52-58% of down and 87-97% of flat signals have a fair comparison. After matching, the largest gaps are 0.15 points on the day's move and 0.03 of the rank scale.
  The matched sharp moves are milder (about 5 points) than all of them (about 7), so the first measure says little about the very largest moves.
  Two earlier versions, matching within the day only and with a looser limit on the day's move, were replaced before any return was read.
- Similar shares in place of the signals: all three FAIL (+0.06%, +0.11%, -0.02%; t 0.9, 1.0, -0.4). A planted rise of 1.0% gives PASS (buy) in all three.
- Each day's returns dealt at random: one deal gave up t -3.1 and a Holm pass, which is why 200 more were run: averages of zero in all three, |t| above 1.96 in 7.0%, 6.5% and 3.5% of deals. The correction above comes from this.
- An effect of about 0.17% (up), 0.27% (down) and 0.14% (flat) over 5 sessions would be found half the time. Real signals bunch in sectors and on news, so the true figures are higher.

## Known limits
Price returns without dividends. A suspended share is sold at its last close. The cause of a jump (block deal, index change, results) is not separated.
