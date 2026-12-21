# Indian Equity Trading & Quant Knowledge Base

> **Purpose**: A self-contained domain playbook synthesized from [SwingEdge Academy](https://www.swingedge.info/learn), [Trendlyne](https://trendlyne.com), [MoneyControl](https://www.moneycontrol.com), [NiftyTrader](https://www.niftytrader.in), Wikipedia quantitative finance literature, institutional Relative Rotation Graph (RRG) playbooks, and empirical Indian NSE research (`urls-explorer` & `bharat-stock-intelligence`). Designed to give developers, quant pipelines, and AI assistants a shared, rigorous conceptual foundation for Indian equity decision-support systems.
>
> **Educational software, not investment advice.** Every rule below describes market mechanics, risk arithmetic, and research discipline—not guaranteed alpha or trade recommendations.

> ### Read this first: what survived testing on this platform's data (2026-12-21)
>
> Sections 1 to 5 describe how discretionary traders talk about markets. They are **vocabulary, not evidence**. When these ideas were tested on NSE
> data, after costs, most of them failed. Do not turn a rule below into a score, a filter or a recommendation because it is written here.
> The current readings are in [measurement.md](.claude/rules/measurement.md), "Already tested".
>
> "Failed" does not always mean "false". The test code and prices were checked on 2026-12-21 and hold up
> ([controls](research/out/harness-controls-20261221/README.md)). Of the 23 daily setups, 2 clearly lose after costs, 8 lean that way, and 13 are
> too close to zero to tell with about five years of data. Treat an idea here as a hypothesis to test, never as a reason to trade.
>
> | Idea in this document | Tested here |
> |---|---|
> | VCP and pivot breakouts, pullbacks to an average, moving-average crosses, candle patterns | 0 of 23 daily setups passed |
> | BOS, CHoCH, fair-value gaps, order blocks | no edge |
> | Opening-range breakout, VWAP cross, first-bar momentum | no edge after costs |
> | Overbought and oversold readings, 5-day spikes | short-term reversal is real, and smaller than the cost of trading it |
> | Low-volatility premium | orders stocks, but the long-only book loses to the index |
> | 12-1 month momentum | positive on 2021-2026, not significant; failed the pre-registered 2011-2020 test |
> | Sector strength and rotation | raises the chance of a high, does not pay as a book |
> | Trailing stops | tight trailing stops tested on daily bars gave false profits even with random entries |
> | Post-earnings drift | a lead on point-in-time profit growth, in a forward test until 2027-06-30 |
> | 200-DMA, VIX and mood-index gates, exposure scaling | the numeric thresholds are conventions, not fitted or validated here; a trend filter did not rescue momentum |
> | Put-call ratio, max pain, highest-OI strikes as support or resistance | put-call ratio showed no edge; the others are untested here |
> | Risk sizing, liquidity limits, surveillance and event checks | sound practice, independent of any edge. Use these |

---

## 1. Horizon Taxonomy & Market Cycle (`intro-swing-vs-day`, `trends-stages`)

| Horizon | Holding Period | Core Edge / Focus | Execution Window (NSE) |
|---|---|---|---|
| **Intraday** | Minutes – hours | High-beta ADR displacement, Opening Range Breakout (ORB), VWAP, 5m SMC structure (`BOS`/`CHoCH`/Liquidity sweeps), relative strength vs Nifty | Cash & F&O; check the broker's square-off time. Exchange hours for F&O stocks changed on 2026-08-03 and 2026-12-07, when a closing auction was added (`market_semantics/ontology.yaml`, `closing-auction`) |
| **Swing / 1-Week** | Days – few weeks | Capturing one expansion leg of price discovery in leading sectors via VCP breakouts or orderly pullbacks | Delivery (`CNC`); multi-day shorts are **not** available in Indian cash equities (F&O only) |
| **Positional / Investing** | Months – years | Earnings growth, ROE, cash conversion, valuation bands, and multi-quarter Stage 2 markup | Delivery (`CNC`) |

### The Four-Phase Price Cycle
1. **Basing (Accumulation)**: Range-bound digestion after a decline; volatility and volume contract as weak supply clears.
2. **Markup (Uptrend)**: Higher highs/higher lows above rising 50/200-DMAs. **Primary zone for long swing setups.**
3. **Distribution (Topping)**: Churning range on heavier volume without upside progress; leadership narrows.
4. **Markdown (Downtrend)**: Lower lows under declining moving averages. Avoid cash-market longs; F&O intraday shorts only.

---

## 2. Top-Down Workflow: Regime → Sector → Stock (`market-regime-relative-strength`, `sector-rotation`, `multi-timeframe-alignment`)

### Step 1: Market Regime & Trade Permission
A setup does not live in isolation; breakouts fail repeatedly in risk-off tapes. Combine orthogonal risk gauges rather than relying on a single indicator:
- **Trend Filter**: Nifty 50 close vs. **200-DMA** (Swing Lab's primary cash/long gate).
- **Market Breadth**: NSE Advances / (Advances + Declines) — distinguishes broad participation from narrow index-heavyweight lifts.
- **India VIX**: `< 12` (calm/risk-on), `12–15` (normal), `15–20` (neutral), `20–28` (elevated volatility — widen stops & cut size), `> 28` (panic/risk-off).
- **Market Mood Index (MMI)**: `< 30` Extreme Fear (watch for basing reversals), `30–50` Fear, `50–70` Greed, `>= 70` Extreme Greed (avoid chasing extended breakouts; tighten trailing stops).
- **Currency & Institutional Flow**: Sudden INR weakening (`USD/INR` rising) and sustained FII cash outflows act as risk-off headwinds; DII inflows buffer drawdowns.
- **Regime Exposure Scaling**: `RISK_ON` → `1.0×` book; `NEUTRAL` → `0.6×` book; `RISK_OFF` → `0.3×` book (or cash for swing longs).

### Step 2: Sector Rotation & RRG Dynamics (`sector-rotation` + RRG)
Institutional capital rotates between sectors over **weeks, not hours**. Relative Rotation Graphs (RRG) plot sectors on a 100-centered grid against Nifty 50/500:
- **RS-Ratio (X-axis)**: Trend of relative strength (`> 100` outperforming benchmark).
- **RS-Momentum (Y-axis)**: Rate of change / velocity of relative strength (`> 100` accelerating).

| RRG Quadrant | Coordinates | Institutional Meaning | Action Bias |
|---|---|---|---|
| **Leading** | `RS-Ratio >= 100`, `RS-Mom >= 100` | Outperforming & accelerating | Focus longs here (breakouts & pullbacks) |
| **Weakening** | `RS-Ratio >= 100`, `RS-Mom < 100` | Still outperforming, momentum slowing | Hold/trail stops; avoid fresh aggressive adds |
| **Lagging** | `RS-Ratio < 100`, `RS-Mom < 100` | Underperforming & decelerating | Avoid longs; prime intraday F&O short candidates |
| **Improving** | `RS-Ratio < 100`, `RS-Mom >= 100` | Underperforming, turning upward | Priority watchlist for next cycle's leaders |

### Step 3: Multi-Timeframe (MTF) Alignment
Most swing losses happen when timeframes disagree:
- **Weekly sets bias**: Sector is `Leading` or `Improving`; stock is outperforming benchmark (`RS` positive) and not rolling over on weekly structure.
- **Daily sets setup**: Constructive base, volatility contraction, or pullback to dynamic support.
- **Intraday sets trigger**: Opening range expansion, 5m `BOS` / `PDH` sweep, and relative volume pulse.

---

## 3. Scanner-to-Trade Workflow & Entry Templates (`scanner-to-trade-workflow`, `entries-pivots-pullbacks`, `chart-patterns`, `advanced-swing-patterns`)

> **Core rule**: A scanner generates *candidates*, never automatic orders. Classify every candidate first, validate the chart, reject weak/illiquid/extended names, and plan risk before execution:
> `Scanner Candidate → Chart & Liquidity Validation → Surveillance/Event Gate → Risk & Sizing Plan → Execute on Trigger → Journal`.

### Geometry vs. Confirmation vs. Quality
1. **Geometry Match**: Pivots fit a recognizable auction shape (VCP, High Tight Flag, Cup/Base, Darvas Box, Channel).
2. **Confirmed Pattern**: A daily close (or live breakout with volume) actually crosses the pattern boundary.
3. **Quality Score**: Graded independently on prior trend, base tightness/symmetry, location near highs, volume dry-up, liquidity, and freshness. *A pretty pattern on a thin, gappy stock is inferior to a plain base on a liquid leader.*

### The Two Classic Swing Entry Templates
1. **Breakout Participation (VCP / Pivot Break)**:
   - Volatility contracts across successive pullbacks (e.g., 10-day range `< 3.6× ATR` within 8% of 52-week high) while volume dries up in the upper half of the base.
   - Enter as price clears the pivot high with volume expansion (`>= 1.3×` 50-day average volume).
2. **Orderly Pullback Participation**:
   - In an established `Leading` sector uptrend (`close > 200-SMA`, `50-SMA > 200-SMA`), buy the 1st or 2nd controlled dip (`-4%` to `+1.5%` over 5 sessions) into a rising **20-EMA**, **50-SMA**, **Anchored VWAP**, or prior broken resistance zone—never buy vertical 5-day spikes (`> +8%`).

### Intraday Execution Rules
- **Longs**: Stock in a strong intraday sector (`up > down`), defending PDH or holding flat on Nifty dips, breaking its 5m/15m opening range or bullish `BOS` with `>= 1.5×` time-of-day volume.
- **Shorts (F&O only)**: Stock in a lagging intraday sector failing to bounce with Nifty, breaking `PDL` or bearish `BOS` with displacement.
- **Avoid first 15-min noise** unless trading a strict ORB rule; avoid entries with no clear invalidation level.

---

## 4. Technical Indicators Without Retail Traps (`moving-averages-deep-dive`, `rsi-momentum-deep-dive`, `macd-deep-dive`, `bollinger-bands-squeeze`, `adx-trend-strength`, `volume-price-confirmation`, `anchored-vwap-pyramiding`, `support-resistance`)

- **Support & Resistance Are Zones, Not Lines**: Crowds cluster around prior highs/lows and round numbers; define bands covering wicks and closes to avoid wick stop-outs.
- **Moving Averages (`20 EMA`, `50 SMA`, `200 SMA`)**: Self-reinforcing institutional reference tracks for regime, trend slope, and pullback support—not standalone crossover signals in sideways markets.
- **Volume Is a Location Question**: Dry-up inside a tight upper base signals seller exhaustion; expansion *at the breakout pivot* confirms institutional demand.
- **RSI (14) — Avoid the 70/30 Trap**: Strong leaders stay `> 70` for weeks; `> 70` measures momentum strength, not an automatic sell signal.
- **MACD (12, 26, 9)**: Use the **zero line** as trend filter (`MACD > 0` = bullish regime) and histogram contraction/expansion for momentum shifts rather than blind crossovers.
- **Bollinger Bands (20, 2σ) Squeeze**: Bandwidth contraction signals stored volatility, **not direction**. Wait for structural close outside the band.
- **ADX (14)**: Unsigned trend-strength regime filter (`> 20–25` favors trend/breakout setups; low ADX warns of range chop). Direction comes from `DI+` vs. `DI−`.
- **Anchored VWAP (AVWAP)**: Anchored to earnings days, major swing lows, or breakouts; tracks volume-weighted average cost of participants since that catalyst—defended lines confirm buyers remain in control.

---

## 5. Risk Management, Sizing, Exits & Expectancy (`risk-stops-sizing`, `atr-stops-position-sizing`, `targets-exits`, `advanced-trailing-exits`, `trade-plan-r-multiple`, `expectancy-risk-of-ruin`, `trade-journaling-review`)

### The Five-Line Trade Plan (Before Entry)
1. **Setup**: Pattern/template and sector context.
2. **Entry Trigger**: Exact price level or confirmation bar.
3. **Invalidation (Stop-Loss)**: Where the thesis is wrong—defined *first* using structure (`10D low`, swing low, Order Block) and volatility (`ATR(14)`).
4. **Position Size**: Fixed account risk (e.g., `0.5%–1.0%` of capital) divided by `(Entry − Stop)` per share, capped by single-stock (`10%`), sector (`25%`), and liquidity (`1%` of 20-day ADT) limits. Volatile stocks automatically get wider stops *and* fewer shares.
5. **Profit & Trail Plan**: Pre-defined R-multiple targets (`2R`, `3R`) and mechanical trailing rules (e.g., swing lows, `20 EMA` close, `3-ATR` trail). **The trail only moves forward (up for longs, down for shorts), never backward.**

### Expectancy Over Win Rate
$$\text{Expectancy (in } R\text{)} = (\text{Win\%} \times \text{Avg Win } R) - (\text{Loss\%} \times \text{Avg Loss } R)$$
A `35%–45%` win rate with losses capped at `1R` and winners running to `2.5R–3R+` compounds strongly, whereas high win-rate strategies without stop discipline suffer tail ruin.

---

## 6. Indian Market Microstructure, Costs & Empirical Quant Lessons (`india-settlement-tax-basics`, `urls-explorer`, `bharat-stock-intelligence`)

### Indian Statutory Friction & Slippage (`indian_market_costs.py`)
Every strategy must clear realistic round-trip NSE costs before claiming edge:
- **Delivery Equity (`CNC`)**: STT `0.10%` on **both** buy and sell legs (`20 bps`), NSE txn + IPFT (`~0.307 bps`/leg), Stamp Duty (`1.5 bps` buy), SEBI fee (`0.1 bps`/leg), `18%` GST on exchange/brokerage, plus flat CDSL DP sell charge (`~₹15.34`).
- **Intraday Equity (`MIS`)**: STT `0.025%` on sell leg only (`2.5 bps`), lower stamp (`0.3 bps` buy), plus brokerage/exchange/GST.
- **Liquidity & Slippage**: Enforce a minimum liquidity screen (this platform serves names from ₹5 crore/day; many effects seen below ₹10 crore/day vanish above it); illiquid smallcaps (`ADT < ₹1–10 cr`) incur severe half-spread floors (`4.7–33.9 bps` one-way).

### Empirical Indian Equity Factor Reality (`urls-explorer/factor_research.py`)
- **Reported by `urls-explorer`, not confirmed here (see the table at the top)**: `12-1 month momentum` (skipping the last month avoids short-term reversal), `60-day relative strength`, and `20-day low volatility` (low-vol premium).
- **Short-term mean-reversion trap**: 1-day to 5-day overextended spikes (`r5 > +8%`) show **negative** next-week rank IC on NSE—wait for tightening or orderly pullbacks rather than chasing vertical candles.
- **Turnover kills raw signals**: Hold buffers and wider rank-exit bands reduce unnecessary churn and STT drag.

### Mandatory Exchange Risk Gates & Data Hygiene
- **Surveillance & Restrictions**: Exclude or flag **NSE ASM** (Long-Term / Short-Term), **NSE GSM** (Stages 0–6), and **F&O Ban List** symbols.
- **Event-Risk Haircut**: Cut position size (e.g., `50%`) when a board meeting or quarterly results date sits within the holding window (`0–7 days`).
- **Multi-Source Catalyst Verification**: Cross-check price/delivery surges against NSE Corporate Announcements, FII/DII flows, bulk/insider deals, analyst consensus, shareholding/pledge changes, DCF/PE bands, and news feeds (`Order / Contract`, `M&A / Capex`, `Earnings`, `Broker Rating`).
- **Point-in-Time Discipline**: Never treat backtests with current Nifty 500/sector maps or unlagged filings as guaranteed live edge; account for survivorship bias, corporate-action adjustments, and exact filing/observation timestamps.

---

## 7. Fundamental Quality, Valuation & Scoring (`trendlyne.com` & `moneycontrol.com`)

### Trendlyne DVM & Piotroski Framework
- **DVM Triad**:
  - **Durability**: Financial strength, multi-year revenue/profit consistency, operating cash conversion, and low leverage.
  - **Valuation**: Relative cheapness vs. peer group and historical trading range (e.g., *P/E Buy/Sell Zones* relative to 1Y/3Y/5Y medians).
  - **Momentum**: Technical posture and buyer demand across moving averages, RSI, MFI, and relative volume vs. the broader universe.
- **Piotroski F-Score (0–9)**: Nine binary accounting checks spanning **profitability** (positive ROA, CFO, CFO > Net Income, rising ROA), **leverage/liquidity** (falling long-term debt, rising current ratio, no equity dilution), and **operating efficiency** (rising gross margin, rising asset turnover). Scores `>= 7` filter out cheap-looking **"value traps"**.
- **Checklist & Ownership Health**: Track **Promoter Holding %**, **Promoter Pledge %** (high/rising pledge signals forced-liquidation risk), and **FII / DII / Mutual Fund QoQ shifts**.

### MoneyControl Institutional, Valuation & Technical Frameworks
- **Core Valuation Multiples**:
  - **P/E & P/B**: Compare against sector median and company's own historical band; low P/E with shrinking ROE can be a value trap.
  - **EV/EBITDA**: $\text{Enterprise Value (Market Cap + Debt} - \text{Cash)} \div \text{EBITDA}$ — capital-structure-neutral multiple essential for capital-intensive sectors (metals, power, telecom, manufacturing).
  - **PEG Ratio**: $\text{P/E} \div \text{Annual EPS Growth \%}$ — normalizes growth stocks (`PEG ~ 1.0` fair value heuristic).
  - **ROE & ROCE**: Capital efficiency (`ROCE` captures pre-tax return across both equity and debt).
- **Bulk vs. Block Deals**:
  - **Bulk Deal**: Total buy or sell volume `> 0.5%` of a company's listed equity shares on an exchange day (normal market).
  - **Block Deal**: Single large institutional trade executed in a dedicated window (minimum `₹10 crore` value).
  - *Caveat*: Large deals show institutional participation, not whether the leg is part of a hedged basket or pair trade.
- **Pivot Points (Intraday Reference Zones)**: Standard, **Camarilla**, and **Fibonacci** pivots (`R1–R3`, `S1–S3`) act as shared institutional reaction levels alongside VWAP and Previous Day High/Low (`PDH`/`PDL`).
- **SWOT Synthesis**: Balances internal **Strengths/Weaknesses** (margins, debt, growth) against external **Opportunities/Threats** (sector tailwinds, macro commodities/FX, regulation).

---

## 8. Indian F&O, Option Chain & Open Interest Mechanics (`niftytrader.in`)

### Writer-First Option Chain Interpretation
In NSE index and stock options, **option writers (sellers)** take larger capital risk and drive major OI walls:
- **Highest Call OI Strike**: Primary overhead **resistance** zone (call writers defend it unless forced to cover).
- **Highest Put OI Strike**: Primary underlying **support** zone (put writers defend it).
- **$\Delta$OI (Change in OI) Matters More Than Static OI**: Tracks live intraday positioning shifts.

### The Four Price × Open Interest Quadrants (Futures & Options)
| Price | Open Interest ($\Delta$OI) | Quadrant | Market Interpretation |
|---|---|---|---|
| **Rising ($\uparrow$)** | **Rising ($\uparrow$)** | **Long Buildup** | Fresh aggressive buying / put writing; stronger trend continuation |
| **Falling ($\downarrow$)** | **Rising ($\uparrow$)** | **Short Buildup** | Fresh shorting / call writing; active bearish pressure |
| **Rising ($\uparrow$)** | **Falling ($\downarrow$)** | **Short Covering** | Trapped shorts buying back; can squeeze sharply but often fades without fresh long buildup |
| **Falling ($\downarrow$)** | **Falling ($\downarrow$)** | **Long Unwinding** | Existing longs booking profit or cutting losses; mild bearish drift |

### PCR, Max Pain, Futures Basis & India VIX
- **Put-Call Ratio (PCR)**: $\text{OI PCR} = \sum \text{Put OI} \div \sum \text{Call OI}$ (separate from Volume PCR). Elevated PCR reflects heavy put writing (bullish support, though extreme readings can signal crowded positioning); watch **price-vs-PCR divergence** (spot rising while PCR falls warns of fragile short-covering).
- **Max Pain**: Strike where aggregate option buyer payout at expiry is minimized (writer profit maximized). Acts only as an expiry-week gravitational reference—not a directional guarantee.
- **Futures Basis & Rollover**: $\text{Cost of Carry (ann. \%)} = \frac{F - S}{S} \times \frac{365}{\text{DTE}} \times 100$. High rollover into next month + rising price signals institutional continuation; negative basis (backwardation) reflects hedging pressure or upcoming dividends.
- **Participant-Wise OI (`FII / DII / Pro / Client`)**: Lagged end-of-day NSE derivatives positioning; FII index futures net shorts often hedge cash equity books rather than representing pure directional bets.
- **India VIX**: Implied 30-day annualized Nifty volatility from the option order book. Rough 1-day standard deviation $\approx \text{VIX} / \sqrt{252}$ (regime/risk gauge, not a directional forecast).

---

## 9. Quantitative Finance & Behavioral Foundations (Wikipedia & Academic Literature)

- **Fama–French Factor Models**:
  - **3-Factor (1992)**: Market excess return, **SMB** (*Small Minus Big* — size), **HML** (*High Minus Low* — book-to-market value).
  - **5-Factor (2014)**: Adds **RMW** (*Robust Minus Weak* — operating profitability) and **CMA** (*Conservative Minus Aggressive* — asset/investment growth).
- **Momentum Anomaly & Crash Risk**: 3-to-12 month winners outperform losers (`12-1M` skips the last month to avoid short-term microstructure reversal). **Momentum crashes** (Daniel & Moskowitz) occur violently during sharp panic rebounds—hence regime filters (`200-DMA`, `VIX`) and drawdown controls are mandatory.
- **Low-Volatility Anomaly**: Contrary to CAPM's linear risk-reward claim, lower-volatility / lower-beta stocks have historically delivered better risk-adjusted returns in published studies. Tested here on 2021-2026 as a long-only book, low volatility lost to both the universe and NIFTY 500.
- **Post-Earnings Announcement Drift (PEAD)**: Stocks reporting positive earnings/revenue surprises tend to drift upward for weeks after announcement as analysts and institutions gradually re-price fundamentals.
- **Risk-Adjusted Ratios & Sizing**:
  - **Sharpe Ratio**: $\frac{R_p - R_f}{\sigma_p}$ (excess return per unit of total volatility).
  - **Sortino Ratio**: Penalizes only downside volatility rather than upside breakout variance.
  - **Kelly / Half-Kelly Criterion**: $f^* = \frac{p b - q}{b}$ maximizes geometric wealth growth, but full Kelly induces severe drawdowns—practitioners use fractional sizing (e.g., quarter/half-Kelly or fixed `0.5%–1%` risk per trade).
- **Behavioral Traps**:
  - **Disposition Effect** (Shefrin & Statman): Selling winners too early (locking in pride) while holding losers too long (avoiding regret/loss realization)—directly solved by **pre-committed mechanical trailing stops** and **fixed 1R cut-losses**.
  - **Recency & Herding Bias**: Chasing 5-day extended movers after headlines instead of entering at low-risk pivots or pullbacks.
- **Market Microstructure (Amihud Illiquidity)**: $\text{ILLIQ} = \text{mean}(|r_t| / \text{Turnover}_t)$ measures price impact per rupee traded; small orders in low-ADT stocks suffer disproportionate spread and slippage drag.

---

## 10. Implementation Map in `market-lab-main` (a separate project; none of these files exist in this repository)

| Domain Concept | Implemented In | Key Endpoints / Functions |
|---|---|---|
| Multi-input Market Regime & Trade Verdict | [lab/quant.py](file:///d:/Github/market-lab-main/lab/quant.py) | `fuse_regime()`, `regime_nowcast()`, `evaluate_trade_decision()` |
| Sector Rotation (RRG) & Top-Down Spotlight | [lab/quant.py](file:///d:/Github/market-lab-main/lab/quant.py), [sx/sources.py](file:///d:/Github/market-lab-main/sx/sources.py) | `sector_rotation()`, `sector_spotlight()`, `sector_rrg()` |
| Cross-Sectional Factors & Cost/ATR Sizing | [lab/quant.py](file:///d:/Github/market-lab-main/lab/quant.py) | `compute_stock_factors()`, `factor_universe()`, `position_size_plan()`, `indian_delivery_cost_bps()` |
| Intraday Live F&O Tape & 5m SMC Setups | [sm/feed.py](file:///d:/Github/market-lab-main/sm/feed.py), [sm/smc.py](file:///d:/Github/market-lab-main/sm/smc.py), [lab/quant.py](file:///d:/Github/market-lab-main/lab/quant.py) | `snapshot()`, `intraday_candidates()`, `command_brief()` |
| Swing VCP Backtest & Live Radar | [lab/swing.py](file:///d:/Github/market-lab-main/lab/swing.py), [lab/swing_live.py](file:///d:/Github/market-lab-main/lab/swing_live.py) | `setup_state()`, `trades_for()`, `scan()` |
| Surveillance, Flows, Valuations & News Catalysts | [sx/sources.py](file:///d:/Github/market-lab-main/sx/sources.py), [lab/research.py](file:///d:/Github/market-lab-main/lab/research.py) | `market_pulse()`, `market_scanners()`, `surveillance_and_events()`, `stock_enrichment()`, `build()` |
| Live Dashboard Panels | [web/brief.html](file:///d:/Github/market-lab-main/web/brief.html), [web/quant.html](file:///d:/Github/market-lab-main/web/quant.html), [web/intel.html](file:///d:/Github/market-lab-main/web/intel.html) | `/api/brief`, `/api/quant/overview`, `/api/quant/factors`, `/api/sources/*`, `/api/research` |
