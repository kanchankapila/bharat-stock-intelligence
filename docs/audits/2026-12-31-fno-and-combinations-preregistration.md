# Do futures and options changes, or popular combinations of our data, predict price moves? Pre-registration (AF-20261231-11)

Written 2026-12-31 16:30 IST, committed with the script before any real return was joined to any signal below. Owner's requests, 2026-12-31: link the change in F&O data with
the price of the stock and of the index; and take the strategies published on the web for combining data, and see whether our data gives a few with an edge.
Read-only. Whatever the result, no score, label, weight or entry rule changes without the owner's yes.

**Purpose.** Decision: whether any F&O or combined reading should be shown as a reason to buy or avoid, for the one-to-four-week horizon. Reader: `.claude/rules/measurement.md`
("Already tested"), which every later study must read. Check: this test.

## What was already known, so it is not asked again

Futures open-interest change (orders stocks the wrong way for a buyer, does not pay), the four build-up labels alone, futures premium (carry), put/call ratio, option skew **level**, implied minus realised
volatility of stocks, participant positions, 1,914 pairs and triples of 28 signs, a 44-input model. On 2026-12-28 each option input was also graded alone; the 5-session change in implied volatility
read -0.010 (t -2.5), nothing in its second half. So that change is not a test here, only part of the description.

| Web strategy | Data we hold | State |
|---|---|---|
| Options lead shares: calls gaining on puts (An, Ang, Bali, Cakici, NBER 19590) | option history from 2021 | **S1** |
| High rollover in the direction of the trend is bullish (broker guides) | two nearest futures from 2021 | **S2** |
| Add F&O data to price, volume and delivery | all of it from 2021 | **S3** |
| Price up, open interest up, delivery up, above the 50- and 200-day average | from 2021 | **S4** |
| Minervini trend template with relative strength | NSE prices 2010 on, dead companies included | **C1** |
| CAN SLIM: trend template, profit growth 25%, buying volume, rising market | the same with quarterly profits, 2016 on | **C2** |
| Index long build-up / short build-up | Nifty futures from 2021 | **I1** |
| Buy the index when VIX is far above real volatility (variance premium) | India VIX and Nifty from 2021 | **I2** |
| Option prices tell how far a stock will move | option history from 2021 | **M1** |
| Option volume against share volume (Johnson and So) | option volume per stock is not stored | not testable |
| Max pain, F&O ban list, order-book and intraday option changes | 27 to 130 sessions | too short |
| Piotroski, magic formula with dated accounts | balance sheets by year not held | not testable |

## Rules

Shares: median traded value of Rs 5 crore or more over 20 sessions, price Rs 15 or more, listed that day (dead companies kept), F&O tests only on names with a futures contract that day. Signal at the close;
bought at the next open; a share locked at its limit at that open is left out; sold at the close 5, 10 or 20 sessions after the signal. Cost 0.50% a round trip, charged on the part of the list that is new.
Data ends 2026-12-24. Always compared with the average share of the same group on the same day, which is charged no cost.

| Test | Signal | Hold | Graded by | Expected |
|---|---|---|---|---|
| S1 | 5-session change of (5% out-of-the-money call volatility minus put volatility), one expiry, 5 or more days left, what the last-day return, 5-day return and volatility explain removed; no results in the last 6 sessions | 5 | daily rank correlation | + |
| S2 | last session before monthly expiry: next month's share of open interest minus the stock's own mean of 3 expiries, times the sign of its 20-session return | 10 | rank correlation per expiry | + |
| S3 | gradient-boosted trees (settings of 2026-12-28, untuned), refitted each January 2022 to 2026 on earlier years, with and without 14 F&O inputs | 5 | difference of the two rank correlations, every 5th session | + |
| S4 | day's return 1% or more, matched open interest up 3% or more, delivery above its 20-session mean, close above its 50- and 200-session averages; days with 3 or more names | 5 | mean above the average F&O share | + |
| M1 | implied volatility, after 20- and 60-session volatility and the 5-session range are removed | 5 | rank correlation with the SIZE of the move | + |
| C1 | close above the 50, 150 and 200 averages, 50 above 150 above 200, 200 rising for a month, 30% above the year's low, within 25% of its high, relative strength in the top 30% | 20 | mean above the average liquid share, windows that do not overlap, 2012 on | + |
| C2 | C1 and profit growth 25% or more (known from the legal filing deadline), more volume on rising than falling days over 50 sessions, market above its 200-session average; 5 or more names | 20 | the same, among shares with profit data, 2016 on | + |
| I1 | change in Nifty futures open interest times the direction of the day, today's and the 5-session return removed; expiry day and the day after left out | 1, open to open | correlation; larger of two p-values (simulated, circular shift) | + |
| I2 | India VIX minus the last 20 sessions' realised volatility | 20 | the same | + |

**Order.** Nine tests, Holm at 5% over all nine. A test ORDERS when it survives Holm in the expected direction, both halves agree and at least 60% of calendar years agree.
**Pays.** Orders, and the list after costs beats the average share (p below 0.05) and makes money on its own. For S1, S2 and S3 the list is the best fifth; for I1 and I2 a long or short Nifty future at 0.144%,
with its average position subtracted. M1 can only pass for size. Only PASS is a lead, and a lead still needs a forward run. A reading in the wrong direction is a FAIL, though it may be noted as a caution to test.
Run once. No threshold, hold or population is changed afterwards; no rescue variants.

## Described, not judged

How each daily change (open interest, futures premium, implied volatility, call-put gap, put/call ratio) moves with the price: 5 days before, the same day, the night after, the next day, the next 5 days; for stocks and
for Nifty and Bank Nifty (whose own future is used). The same-day link is what the owner asked to see; it cannot be traded, because the file arrives after the close.

## What this cannot show

- C1 is close to 12-1 momentum, which already read +0.56% net per 20 sessions on 2013 to 2020 without being proven. Its years are not untouched. S3's inputs and years were also read before.
- 2021 to 2026 is about 270 independent weeks for stocks and one market cycle for the index. I2 has about 69 independent windows and could only find a large effect.
- Profit figures are as stored today, not as first published, and cover 947 companies, mostly ones that still exist; C2 is therefore compared only with the same companies.
- S1 leaves out about four in ten F&O names a day, mostly in the week after each expiry. A results date still ahead is not removed, because removing it would use later knowledge.
- I1 removes the day's own return with one regression over all years, a mild use of later data.

## The check before the run (`research/out/fno-and-combinations-20261231/check.txt`)

On shuffled returns nothing passes (nine tests once, eight tests on six more seeds). With an effect planted, all nine find it. The F&O file and the price panel share every name (307 of 307).
Smallest effect each test could prove at the first Holm step (from the shuffled run): rank correlation 0.009 (S1), 0.028 (S2), 0.017 (S3), 0.007 (M1); return a trade 0.30% (S4), 0.33% (C1), 0.66% (C2); correlation 0.09 (I1), 0.23 (I2).
While the check was being built, S4 first had a volume condition too; it matched under one share a day, so it was dropped. Only shuffled returns had been seen.
