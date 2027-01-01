# Do futures and options changes, or popular combinations of our data, predict price moves? Results (AF-20261231-11)

Rules: `2026-12-31-fno-and-combinations-preregistration.md`, committed before the run (`5a808e13`, `b9b2ec71`). Run once on 2026-12-31. Code and full output: `research/out/fno-and-combinations-20261231/`.

**Answer.** Futures and options move with the price on the same day, but say almost nothing about the next day that pays for the trade. They do tell how FAR a stock will move.
Of the popular recipes, buying strong uptrends passed as registered. It is one lead, trend following, not two, and it is not proven: the trend template is no better than plain momentum, CAN SLIM beat momentum from 2016 but not measurably since 2021, and a forward run to confirm it needs about seven years.

## The registered verdicts, unchanged

| Test | Dates (independent) | Before costs | t | After 0.50% (t) | Verdict |
|---|---|---|---|---|---|
| S1 calls gain on puts, 5 sessions | 922 (184) | rank correlation -0.015 | -4.5 | -0.51% | **FAIL**, wrong direction |
| S2 high rollover with the trend, 10 sessions | 67 | +0.019 | 2.0 | -0.30% | **FAIL** |
| S3 futures and options added to a price, volume and delivery model | 244 | +0.029 (0.027 without, 0.056 with) | 4.0 | -0.12% (-0.23% without) | **ORDERS, DOES NOT PAY** |
| S4 price, open interest and delivery up, above the 50- and 200-day averages | 479 (96) | -0.11% a trade | -1.2 | -0.62% | **FAIL** |
| M1 option price and the SIZE of the next 5-session move | 1,338 (268) | +0.102 beyond past volatility | 21.2 | not a trade | **PASS, size only**, 6 of 6 years |
| C1 trend template, 20 sessions, 2012 on | 182 | +0.71% | 3.5 | +0.49% (2.3) | **PASS**, 13 of 15 years |
| C2 CAN SLIM: C1, profit growth 25%, buying volume, rising market, 2016 on | 88 | +1.46% | 5.0 | +1.22% (4.2) | **PASS**, 10 of 10 years |
| I1 Nifty futures build-up, next day | 1,325 | +0.015 | 0.5 | -0.05% | **FAIL** |
| I2 Nifty when VIX is above real volatility, 20 sessions | 1,381 (69) | +0.028 | 0.4 | +0.11% (0.2) | **FAIL** |

After-cost figures are against the average share of the same group, which is charged nothing. Nine tests, Holm at 5%.

## Judgement after checking the two passes (`audit.txt`, `audit2.txt`: about 45 extra readings, all after the result, so they can only weaken it)

**C1 stands, but it is momentum under another name.** Against the plain best 30% by 12-month momentum on the same dates it adds +0.12% (t 0.8).
Shares moved to restricted trading and sold there: +0.47%. Thirteen overnight moves were left out of held trades: every one sits at the ratio of a split, bonus, demerger or special dividend, none is a crash.
(Counting them as losses gave t 1.72; that reading is wrong.) From all 20 possible starting days: +0.26% to +0.64%. Fewer than half the trades (48.0%) beat the average share; the typical trade loses 0.47% to it.

**C2 is smaller than it looks.** The first vendor's profits are held for today's served universe: 864 of its 960 companies trade Rs 5 crore or more a day now, against 180 of the 1,952 others. That picks winners in advance.
With a second vendor (MarketsMojo, about 2,500 companies, 93 of them no longer active):

| | After costs, a period | t |
|---|---|---|
| C2, second vendor, 2013-06 on (116 periods) | +1.01% | 3.2 |
| C2, second vendor, 2016-06 on | +0.94% | 2.8 |
| C2, second vendor, 2021 on | +0.79% | 3.9 |
| only the companies the first vendor lacks, 2016-06 on | +0.62% | 1.2 |
| what the profit and volume rules add to the trend template, 2016-06 on, first / second vendor | +0.30% / +0.32% | 2.0 / 1.6 |
| the same from 2021 | +0.01% / -0.04% | 0.0 / -0.3 |

C2 against plain 12-month momentum on the same dates:

| | From 2016 | From 2021 |
|---|---|---|
| first vendor | +0.64% (t 3.5) | +0.21% (t 0.9) |
| second vendor | +0.48% (t 2.2) | +0.11% (t 0.6) |

It did beat momentum over the whole period; since 2021 the difference cannot be told from zero.

So the profit rule has added nothing for six years. What is left is: **strong uptrends, bought while the whole market is above its 200-day average**, +0.6% to +0.9% a month after costs against the average share.
With the market below that average the C2 rule lost 0.47% (26 periods, t -0.6). C1 without the market rule also earned its gain mostly in periods when the average share fell (+1.04%, against +0.14% when it rose), so it is not simply a bet on a rising market. That the market rule helps the trend template was seen only after the result.

Half the trades lose to the average share (median +0.02%), so a few large winners make the mean, and the list held about 40 names for 20 sessions. **It was not tested on ten names or on a hold of one to two weeks**; because the gain comes from a few large winners, a short list may miss it.
The deepest fall of the list was 35%.

**Against earlier results.** The momentum, profit-growth and low-volatility blend read +0.24% a month (t 1.2) and a two-part blend failed. Those averaged ranks; this needs every condition at once. The 20-session model of 2026-12-31 read
+0.57% (t 2.2), also no better than momentum. All of these look at the same years, so they are one piece of evidence seen several ways.

**Forward run.** To confirm +1.0% a period at 80% power takes 62 periods held, about 7 years; if the truth is half that, about 27 years. Not started: the owner decides.

## The link the owner asked about

Average daily rank correlation, about 190 F&O shares, 2021 to 2026:

| Change today in | the 5 days before | same day | overnight after | next day | next open to day 5 | size of today's move |
|---|---|---|---|---|---|---|
| futures open interest | -0.07 | -0.13 | +0.05 | -0.02 | -0.02 | +0.08 |
| futures premium, next month over this | +0.03 | -0.12 | +0.02 | +0.01 | +0.01 | -0.01 |
| implied volatility | +0.01 | -0.05 | +0.04 | -0.02 | -0.01 | +0.09 |
| call minus put volatility | 0.00 | -0.01 | +0.03 | -0.01 | -0.01 | +0.01 |
| put/call open interest | +0.02 | **+0.30** | -0.02 | +0.02 | +0.01 | +0.04 |

| Nifty (Bank Nifty alike) | the 5 days before | same day | next day | next 5 days |
|---|---|---|---|---|
| put/call open interest | -0.28 | **+0.75** | +0.05 | +0.05 |
| India VIX | +0.10 | **-0.51** | 0.00 | +0.01 |
| implied volatility | +0.09 | **-0.35** | +0.03 | +0.02 |
| futures open interest | -0.07 | -0.11 | +0.03 | +0.03 |

For the index about 0.05 is the smallest value that differs from zero. The four build-up labels split the days almost evenly (21% to 28% each). The file comes out after the close, so the same-day link cannot be traded,
and the overnight part is gone before the next open. **An F&O change describes today's move. It is not a forecast.**

## What can be used

- **Size, not direction (M1).** For F&O shares the option price says more about how far the share will move in the next week than past volatility does. It could set stops and position size. Changing either needs the owner's yes and its own test.
- **Caution, not a signal (S1).** When calls gain on puts the share tends to do slightly worse. It is a FAIL here, and a caution would need its own registered test.
- **Do not show** the build-up label or the rollover as a reason to buy.

## Data that is missing, by what it would settle

| Missing | Would settle | Can we get it |
|---|---|---|
| Option volume per share since 2021 | option against share volume, the best-known untested option signal | yes: the NSE files our option history was built from carry it, and we kept only the put/call ratio of it; needs a re-download |
| Profits as first filed, 2021 to September 2025 | every results-based test, on figures as the market saw them, dead companies included | yes: we hold about 71,000 filing links from before October 2025, and only later filings are read; four of four old links tried still open. It would not rescue the C2 profit rule, which has added nothing since 2021 |
| F&O ban list before 2026-11-20 | what happens when a share enters or leaves the ban | NSE has it from October 2010; tested 2027-01-01, nothing over 5 sessions (AF-20270101-07) |
| Balance sheets by year, as first published | Piotroski and magic formula | not worth it (AF-20261230-26) |

## Limits

One market cycle for F&O data. Profits are as stored today. The compared group is an equal-weight average, not an index fund. S3 used one random seed. The published figures are averages over many names and years, not a forecast for any share.

Web sources, used as hypotheses only: [options and the next month's stock returns](https://www.nber.org/papers/w19590.pdf), [option to stock volume](https://ideas.repec.org/a/eee/jfinec/v106y2012i2p262-286.html),
[NSE working paper 81](https://nsearchives.nseindia.com/content/research/Paper81.pdf), [rollover explained](https://www.5paisa.com/blog/fno-rollover-explained-nifty-stock-futures), [trend template screen](https://screener.in/screens/2419704/mark-minervini-trend-template), [trend template backtest](https://www.marketinout.com/blog/minervini-trend-template-backtest-markets).
