"""
Data cards — table-level documentation.

A card is the shortest honest answer to "can I use this table, and how?". It carries the
facts that live nowhere in the database: the grain, who writes it, how stale it should be,
the traps, and — most importantly — the **training-use verdict** together with the columns
that must never be features.

`expected_lag_hours` is measured from the event a row describes to the earliest time the row
should exist (post-market bhavcopy ≈ 5h after the close; NSE delivery data is T+1; intraday
snapshots ≈ 30 minutes). It is a SERVICE-LEVEL EXPECTATION, not a measurement of actual
freshness — `introspect.freshness()` measures the real thing against the live database, and
the generated `coverage.json` reports both so the gap between intent and reality is visible.
"""
from typing import Tuple

from ..model import DataCard


def _c(table: str, label: str, entity: str, pk: tuple, description: str, *,
       grain: str = "", cadence: str = "daily", fresh: str = None, lag: float = None,
       writers: tuple = (), caveats: tuple = (), use: str = "allowed",
       forbidden: tuple = ()) -> DataCard:
    """Compact card constructor, so each card's shape stays visible in the file."""
    return DataCard(
        table=table, label=label, entity=entity, grain=grain or "(" + ", ".join(pk) + ")",
        pk=tuple(pk), description=description, cadence=cadence, freshness_column=fresh,
        expected_lag_hours=lag, writers=tuple(writers), caveats=tuple(caveats),
        training_use=use, forbidden_columns=tuple(forbidden),
    )


def cards() -> Tuple[DataCard, ...]:
    return (
        _c("stock_ohlcv", "Daily OHLCV bars", "Bar", ("symbol", "date"),
           "One daily OHLCV bar per symbol per session. The platform's only self-owned "
           "source of truth and the basis of every return calculation.",
           cadence="per_session", fresh="date", lag=5.0, use="caution",
           writers=("nse_bhavcopy_fetcher.py", "bse_bhavcopy_fetcher.py"),
           forbidden=("is_suspect",),
           caveats=("Price basis is per ROW, in `adjustment_basis` "
                    "(nse_bhavcopy_raw / split_only / split_dividend). Mixing bases inside "
                    "one series corrupts a backtest silently.",
                    "Suspect bars are flagged, not deleted: filter `is_suspect = 0` before "
                    "building a panel, and read `suspect_reason` rather than imputing.")),

        _c("intraday_ohlcv", "Intraday bars", "IntradayBar",
           ("symbol", "datetime", "interval"),
           "Sub-daily OHLCV with VWAP for a single interval (15m) over recent history.",
           cadence="intraday_15m", fresh="datetime", lag=0.5,
           writers=("intraday_fetcher.py",),
           caveats=("History is shallow next to the daily panel — not a substitute for "
                    "`stock_ohlcv` in any long-horizon study.",)),

        _c("stock_delivery_data", "Daily delivery data", "DeliveryObservation",
           ("symbol", "date"),
           "Deliverable quantity as a share of traded quantity: the platform's highest-"
           "frequency ownership proxy, published T+1 by the exchange.",
           cadence="daily_t_plus_1", fresh="updated_at", lag=24.0, use="allowed",
           writers=("stock_delivery_fetcher.py",),
           caveats=("T+1 by construction: no signal dated the same session can have used it.",
                    "A sibling table (`stock_delivery_volume`) carries the same concept with "
                    "different column names and different series coverage.")),

        _c("stock_delivery_volume", "Delivery volume (series-level)", "DeliveryObservation",
           ("symbol", "date", "series"),
           "Delivery and traded quantity broken out by NSE trading series.",
           cadence="daily_t_plus_1", fresh="fetched_at", lag=24.0, use="caution",
           writers=("stock_delivery_fetcher.py",),
           caveats=("Series-level grain: summing across series double-counts a symbol that "
                    "trades in more than one.",)),

        _c("stock_master", "Instrument master", "Equity", ("symbol",),
           "One row per exchange ticker with its ISIN and every vendor-private id the "
           "platform uses to reach that instrument at each provider.",
           cadence="on_change", use="context",
           writers=("sync_stock_master.ts", "syncAllStockMappings.ts"),
           caveats=("Keyed on TICKER, not ISIN: a company listed on both NSE and BSE is two "
                    "rows here and one instrument elsewhere.",
                    "The vendor id columns (mcsymbol, tlid, companyid, tickertape_sid, "
                    "scripcode, fincode) are private to their providers — joining one "
                    "vendor's id to another's is a defect, not a join.",
                    "`sector` was EMPTY for every row as of 2026-09-21; sector arrives "
                    "downstream on the signal tables instead.")),

        _c("company_profiles", "Company profile", "CompanyProfile", ("symbol",),
           "Vendor narrative and high-level growth attributes for the issuer.",
           cadence="on_change", fresh="last_updated", use="caution",
           writers=("company_profile_fetcher.py",),
           caveats=("`description` is vendor free text, and `growth_score` / `ai_analysis` "
                    "are derived — neither is an observation.",)),

        _c("corporate_actions", "Corporate actions", "CorporateAction",
           ("symbol", "ex_date", "action_type"),
           "Dividends, splits, bonuses and rights with their ex/record dates — the anchor "
           "for price adjustment and event-aware risk filtering.",
           cadence="event_driven", fresh="ingested_at", use="allowed",
           writers=("mc_corporate_actions_fetcher.py",
                    "investsights_corporate_actions_fetcher.py"),
           caveats=("The table also carries `Quarterly Results` rows, which are not capital "
                    "actions at all — filter `action_type` before computing an adjustment "
                    "factor or an event count.",)),

        _c("fundamentals_history", "Fundamental snapshots", "FundamentalSnapshot",
           ("symbol", "as_of_date"),
           "Dated snapshots of accounting ratios, market cap and the Piotroski score.",
           cadence="vendor_periodic", fresh="captured_at", use="caution",
           writers=("trendlyne_fundamentals_fetcher.py",
                    "investsights_fundamentals_fetcher.py"),
           caveats=("Vendor restatements mean re-fetched history differs from what was "
                    "knowable at the as-of date; only the captured row is point-in-time "
                    "honest.",
                    "Vendor-derived ratios of undocumented derivation — NOT the same objects "
                    "as XBRL-tagged filings (see standards.py).")),

        _c("analyst_estimates_history", "Analyst estimate snapshots", "AnalystEstimate",
           ("symbol", "as_of_date"),
           "Consensus rating counts, target prices and next-period estimates captured per "
           "as-of date: one of the few genuinely leading datasets here.",
           cadence="vendor_periodic", fresh="captured_at", use="caution",
           writers=("trendlyne_analyst_targets_fetcher.py",),
           caveats=("`buy_count` / `sell_count` count ANALYSTS; they share count properties "
                    "with screener counts and must never be summed with them.",
                    "The revision trio derived from this table is not yet graded.")),

        _c("eps_surprise_history", "Earnings surprises", "EarningsSurprise",
           ("symbol", "quarter"),
           "Actual versus estimated profit and revenue per quarter, with the surprise "
           "computed per line.",
           cadence="vendor_periodic", fresh="fetched_at", use="caution",
           writers=("eps_surprise_fetcher.py",),
           caveats=("Keyed by vendor `scid` alongside `symbol`; the scid route runs through "
                    "`mc_scid_map`. Keep both when joining.",
                    "`quarter` is a fiscal label (Q2FY26), not a date — sequencing it as a "
                    "string sorts incorrectly across a year boundary.")),

        _c("insider_trades", "Insider transactions", "InsiderTransaction",
           ("symbol", "date_iso", "acquirerName"),
           "Promoter and insider buy/sell filings with quantity, rupee value and the "
           "percentage of capital transacted.",
           cadence="event_driven", use="caution",
           writers=("moneycontrol_fetcher.py",),
           caveats=("Filed with a lag: treat the filing date as the earliest knowable time, "
                    "not the trade date.",
                    "Graded WEAK standalone on this platform (net flow not significant) — "
                    "retained as a confluence input only.",
                    "`valueInr` is rupees as a bare number with no currency term attached.")),

        _c("block_deals", "Block and bulk deals", "BlockDeal", ("symbol", "date", "id"),
           "Off-book and bulk transactions with quantity, price, counterparty and value.",
           cadence="daily", fresh="fetched_at", use="caution",
           writers=("block_deals_fetcher.py", "mc_block_deal_history_fetcher.py"),
           caveats=("`value_cr` is CRORES as a bare float — multiply by 1e7 for rupees and "
                    "state that assumption wherever the number is used.",
                    "`trade_type` is stored in mixed case by different fetchers: normalise "
                    "with UPPER() before aggregating buys against sells.",
                    "Block-deal features exist downstream but graded weak standalone.")),

        _c("stock_mf_holdings", "Mutual-fund holdings", "MFHolding", ("symbol", "date"),
           "Aggregate mutual-fund ownership per disclosure date, with fund count and the "
           "change versus the previous disclosure.",
           cadence="vendor_periodic", fresh="fetched_at", use="allowed",
           writers=("mf_stock_holdings_fetcher.py",),
           caveats=("Disclosure-grain, not daily: a row describes a filing period, so any "
                    "panel build must state its carry-forward rule.",)),

        _c("news_sentiment_items", "News and announcements", "NewsItem", ("id",),
           "Scored news articles and exchange announcements across 15 years — the only "
           "panel here deep enough for a real event study.",
           cadence="intraday", fresh="published_at", lag=1.0, use="caution",
           writers=("news_fetcher.py", "finbert_scorer.py"),
           caveats=("Two sentiment sources coexist — vendor `sentiment` and FinBERT `tone_*` "
                    "— and they can disagree (`sentiment_conflict`). State which one a study "
                    "used.",
                    "`symbols_json` is an array, not a foreign key: join through "
                    "`news_symbol_link`, never by string matching.",
                    "Knowable only from `published_at`, never from the event described.")),

        _c("news_symbol_link", "News-to-symbol links", "NewsItem", ("news_id", "symbol"),
           "Exploded news/announcement to symbol mapping with per-link sentiment — the "
           "joinable form of the mention relation.",
           cadence="intraday", fresh="published_at", lag=1.0, use="allowed",
           writers=("news_fetcher.py",),
           caveats=("One article yields many rows, so counting rows counts MENTIONS, not "
                    "articles — the two differ and the difference is usually the signal.",)),

        _c("nse_corporate_announcements", "NSE corporate announcements", "NewsItem", ("seq_id",),
           "Exchange-filed corporate announcements with category, summary, XBRL flag, and "
           "dissemination timestamp.",
           cadence="intraday", fresh="disseminated_at", lag=0.5, use="allowed",
           writers=("nse_corporate_announcements_fetcher.py",),
           caveats=("Knowable only from `disseminated_at` / `announced_at`, never from "
                    "`fetched_at`.",)),

        _c("nse_results_filings", "NSE integrated results filings", "CorporateAction",
           ("symbol", "period_end", "seq_number"),
           "Exchange-filed quarterly and annual financial results metadata with filing, "
           "broadcast, and first-observed timestamps plus XBRL links.",
           cadence="event_driven", fresh="broadcast_ts", use="allowed",
           writers=("nse_results_filings_fetcher.py",),
           caveats=("Point-in-time: use `filing_ts`, `broadcast_ts`, or `first_observed_at` "
                    "as the earliest knowable time — never `period_end`.",)),

        _c("so_option_chain", "Stock option chain", "OptionChainRow",
           ("symbol", "date", "expiry", "strike"),
           "Per-strike, per-expiry option grid: call and put premium, volume, OI, IV and "
           "greeks.",
           cadence="daily", fresh="fetched_at", use="caution",
           writers=("stock_option_chain_fetcher.py",),
           caveats=("A grid, not a time series: one session produces many rows per symbol, "
                    "so a naive join multiplies the parent row count.",
                    "Stock option history is far shallower than the index panels.",)),

        _c("stock_futures_oi_history", "Stock futures positioning", "FuturesPositioning",
           ("source", "symbol", "date", "expiry"),
           "Stock-futures open interest, buildup label, rollover percentage, basis and "
           "cost of carry per expiry and session.",
           cadence="daily", fresh="fetched_at", use="caution",
           writers=("mc_stock_futures_oi_fetcher.py", "nse_fo_bhav_history_fetcher.py"),
           caveats=("`source` matters: the MoneyControl rows start 2026-08-21 and store the NEAR "
                    "MONTH only, while the NSE F&O bhavcopy reduction (AF-20261113-03) carries "
                    "history and every expiry. Filter on `source` before building a panel.",
                    "Near-month rows are distorted around each monthly expiry: positions ROLL to "
                    "the next month, so `oi_change` / `oi_buildup` read covering or unwinding "
                    "while all-expiry OI is building (live 2026-11-19: IRFC -22.1% near month vs "
                    "+9.1% all expiries). Sum all expiries, or exclude expiry week, before "
                    "measuring (AF-20261119-09).",
                    "`oi_buildup` uses 'Buildup' spelling while the option-chain table uses "
                    "'Build Up': never compare those strings across the two.")),

        _c("nse_participant_positions", "F&O participant positions", "ParticipantPositioning",
           ("trade_date", "kind", "client_type"),
           "NSE participant-wise open interest and volume: FII, DII, Pro and Client long/short "
           "contracts in index and stock futures and options, per session.",
           cadence="daily", fresh="fetched_at", lag=4, use="caution",
           writers=("nse_fo_market_positioning_fetcher.py",),
           caveats=("Market-wide (no symbol): a regime/timing input, never a cross-sectional "
                    "factor. Contracts, not shares or notional.",
                    "Served back to 2022-01-03; nightly from 2026-11-19, history only after the "
                    "one-off backfill (AF-20261119-19). Ungraded.")),

        _c("fii_dii_flow", "FII and DII daily cash-market flow", "MarketContextObservation", ("date",),
           "Market-wide net buy/sell value of foreign and domestic institutions per session, INR crore.",
           cadence="daily", fresh="fetched_at", use="context",
           writers=("fii_dii_fetcher.py", "fii_dii_history_fetcher.py", "fii_dii_backfill.py"),
           caveats=("Market-wide: one value per day, identical for every stock, so it is regime or "
                    "timing context with no cross-section to rank stocks on.",
                    "One row per date. `source` is the LAST writer while the nets are merged with "
                    "COALESCE, so a row can mix providers: investsights (2016 to 2026-12-03), "
                    "tradebrains (2023-11 to 2026-09), NSE and NSE_PROVISIONAL (latest). Mean absolute "
                    "`fii_net` by source runs from about 1,400 to 4,700, so the sources do not "
                    "measure the same segment: never splice or difference across a source change.",
                    "`NSE_PROVISIONAL` rows are replaced when the final file lands; a value read on "
                    "the day can differ from the same date read later.",
                    "Ungraded: no measurement of any flow input yet.")),

        _c("earnings_calendar_snapshots", "Earnings calendar snapshots", "MarketContextObservation",
           ("snapshot_date", "provider_symbol", "result_date"),
           "Provider-published results dates as captured on each snapshot day, with consensus "
           "estimates and an announced flag.",
           cadence="daily", fresh="known_at", use="context",
           writers=("investsights_earnings_calendar_fetcher.py",),
           caveats=("Point-in-time: filter on `known_at <= as_of`, never on `result_date` alone. A "
                    "scheduled date moves, and the same event repeats on every snapshot until it "
                    "passes.",
                    "`provider_symbol` is the vendor spelling; `symbol` is NULL on about 3% of rows "
                    "(unresolved), so an event can be missing for a name that has one.",
                    "History starts 2026-11-17: no earnings window can be reconstructed before it.")),

        _c("nse_fo_ban_list", "F&O ban list", "TradabilityConstraint", ("trade_date", "symbol"),
           "Securities in the F&O ban period for a trade date (open interest above 95% of the "
           "market-wide position limit).",
           cadence="daily", fresh="fetched_at", use="context",
           writers=("nse_fo_market_positioning_fetcher.py",),
           caveats=("`trade_date` is the NEXT session the ban applies to, taken from the file.",
                    "No row on a day nothing is banned; history exists only from 2026-11-19 "
                    "because NSE serves only the current file.")),

        _c("fno_rollover", "Futures rollover", "FuturesPositioning", ("symbol", "date"),
           "Near-versus-next expiry open interest with the rollover percentage and the "
           "annualised cost of carry.",
           cadence="daily", fresh="fetched_at", use="caution",
           writers=("fno_rollover_fetcher.py",),
           caveats=("Two open-interest columns in one row share the same semantic property; "
                    "which one a study used must be stated explicitly.",)),

        _c("index_max_pain", "Index max pain", "IndexDerivativesSnapshot",
           ("index_name", "date", "expiry"),
           "Max-pain strike with aggregate call/put open interest and the index PCR, per "
           "index and expiry.",
           cadence="daily", fresh="fetched_at", use="context",
           writers=("mc_index_oi_fetcher.py",),
           caveats=("Aggregate OI columns share the leg-level OI property; they are NOT "
                    "per-strike values.",
                    "Max pain is a mechanical calculation, not a prediction — graded here as "
                    "an unvalidated research candidate.",)),

        _c("nt_index_pcr_ts", "Index PCR time series", "IndexDerivativesSnapshot",
           ("index_name", "ts", "expiry"),
           "Intraday index put-call ratio time series measured on OI, volume and OI change.",
           cadence="intraday", fresh="fetched_at", lag=0.5, use="context",
           writers=("nt_pcr_ts_fetcher.py",),
           caveats=("Three PCR columns share one property; they measure different things "
                    "(OI, volume, OI change) and are not interchangeable.",)),

        _c("mover_snapshots", "Mover snapshots", "MoverSnapshot",
           ("source", "trade_date", "symbol", "rank"),
           "Ranked intraday mover lists from vendor feeds: the within-day event backbone "
           "behind the mover studies and breakout detectors.",
           cadence="intraday", fresh="captured_at", lag=0.5, use="allowed",
           writers=("mover_screener_fetcher.py",),
           caveats=("`rank` is per source per capture — comparable only within one source "
                    "and one instant.",
                    "`metric_value` is source-specific in meaning; the raw body is retained "
                    "in `payload_json` for the cases where it matters.")),

        _c("stock_event_triggers", "Stock event triggers", "EventTrigger", ("date", "symbol"),
           "Detector output per symbol and date: which composite trigger classes fired, "
           "with news counts and bullish-tenure state.",
           cadence="daily", fresh="computed_at", use="allowed",
           writers=("event_triggers.py",),
           caveats=("`triggers` is a comma-joined string with inline thresholds "
                    "(`CROWDED_NEWS p90`) — parse the class token, never the whole value.",)),

        _c("market_regimes", "Market regimes", "RegimeState", ("date",),
           "The macro regime label per session with its posterior probability, the HMM "
           "state path and the model's input features.",
           cadence="daily", fresh="computed_at", use="context",
           writers=("regime_detector.py",),
           caveats=("This is a WEIGHT GATE, not a signal: it re-blends engine weights. "
                    "Treating a regime label as alpha inverts its role.",
                    "Regime history is short relative to price history, so per-regime splits "
                    "lose power fast — always report the per-regime n.",)),

        _c("market_breadth", "Market breadth", "BreadthObservation", ("date",),
           "Participation statistics: share of the universe above its 200-day average, "
           "advance/decline ratio, and net highs minus lows.",
           cadence="daily", fresh="computed_at", use="context",
           writers=("market_breadth.py",),
           caveats=("Computed over this platform's own universe definition, so the numbers "
                    "are not comparable to a vendor breadth series without re-basing.",)),

        _c("intraday_regime_history", "Intraday regime history", "RegimeState",
           ("computed_at", "date"),
           "Within-session risk state with the composite, VIX, PCR, INR move and basis that "
           "produced it.",
           cadence="intraday", fresh="computed_at", lag=0.5, use="context",
           writers=("intraday_ranker.py",),
           caveats=("`breadth_score` shares the composite property; it is a sub-score, not "
                    "the composite.",)),

        _c("sector_rrg_history", "Sector rotation history", "SectorRotationPoint",
           ("sector", "week_date"),
           "Weekly relative-rotation coordinates and quadrant per sector — the intended "
           "input to sector-plus-stock relative strength.",
           cadence="weekly", fresh="fetched_at", use="context",
           writers=("trendlyne_sector_rotation_fetcher.py",),
           caveats=("The sector-to-stock relative-strength link is a RESEARCH CANDIDATE: "
                    "named in the master report as an experiment, not an established edge.",
                    "Weekly cadence against a daily stock panel means any sector feature is "
                    "carried forward within the week — the carry rule must be stated.",)),

        _c("technical_signals", "Technical signal panel", "TechnicalSignal",
           ("symbol", "date"),
           "The wide per-symbol, per-date technical panel: indicators, regime stamp, flow "
           "and fundamental context columns, plus model probability outputs.",
           cadence="daily", fresh="computed_at", lag=5.0, use="caution",
           writers=("technical_analysis_engine.py", "feature_engineering.py",
                    "backfill_technical_features.py"),
           forbidden=("win_probability", "calibrated_win_probability", "ai_insight"),
           caveats=("Over 300 columns of MIXED provenance: raw indicators, vendor opinions "
                    "(ext_* / mc_* / tl_* prefixes) and model outputs sit side by side. Use "
                    "the binding table to tell them apart.",
                    "`win_probability` and `calibrated_win_probability` are model OUTPUTS — "
                    "feeding them back in leaks the model into its own inputs.",
                    "`ai_insight` is generated text.",
                    "`adx` on `signal_type = 'GRID'` rows dated before 2026-12-28 is an unsmoothed "
                    "14-bar DX, not ADX (AF-20261227-10). `rsi` is Wilder on every row since the "
                    "2026-12-05 rewrite (AF-20261119-15).")),

        _c("technical_signal_observations", "Technical signal mutation ledger", "TechnicalSignalObservation",
           ("observation_id",),
           "Immutable, transaction-time journal of every insert, update, and row removal applied "
           "to the technical_signals compatibility projection.",
           cadence="on_write", fresh="recorded_at", use="context",
           writers=("journal_technical_signal_mutation",),
           caveats=("This ledger records when the platform mutation occurred; a feature's "
                    "economic observation/availability time still comes from its source contract.",
                    "writer_hint is provenance metadata, not a model feature.")),

        _c("feature_store", "Feature store", "FeatureVector",
           ("symbol", "date", "timeframe"),
           "Raw engineered returns, moving averages, oscillators, volatility, volume "
           "and flow observations alongside explicitly separated forward labels.",
           cadence="daily", fresh="date", lag=5.0, use="caution",
           writers=("feature_engineering.py",),
           forbidden=("target_ret_1d", "target_ret_5d", "target_ret_15d",
                      "target_dir_1d", "target_dir_5d", "target_dir_15d"),
           caveats=("Values are the engineering layer's own output, so their meaning is set "
                    "by `feature_engineering.py` at a specific commit — cite the feature "
                    "version when a result depends on it.",
                    "The active ensemble selects particular columns through its own SQL "
                    "and derives a separate model matrix; this is not its complete input schema.",
                    "Pre-rebuild rows are not comparable with post-rebuild rows.",
                    "Fast-growing hypertable, so compression and retention apply and deep "
                    "history may be compressed away.")),

        _c("stock_fundamentals", "Current fundamental values", "FundamentalSnapshot", ("symbol",),
           "Latest fundamental and valuation fields used by the ensemble's scoring query.",
           cadence="vendor_periodic", fresh="last_updated", use="caution",
           caveats=("Current snapshot, not historical availability: do not replace the "
                    "training loader's dated fundamentals_history join with this table.",
                    "Provider ratio units and missing values retain their source meanings; "
                    "a fresh row does not establish per-field coverage.")),

        _c("credit_rating_events", "Credit rating announcements", "MarketContextObservation",
           ("bse_code", "announcement_date", "rating_agency"),
           "Announcement-dated rating actions counted by the ensemble's credit features.",
           cadence="event_driven", fresh="fetched_at", use="caution",
           writers=("credit_rating_fetcher.py",),
           caveats=("Join through the verified stock identity, not company-name similarity.",
                    "Announcement date is economic time; fetched_at records ingestion. "
                    "Historical joins must not imply earlier platform knowledge.")),

        _c("historical_fno_sentiment", "Historical stock derivatives context", "MarketContextObservation",
           ("symbol", "date"),
           "Stock-level PCR, max pain and implied-volatility observations selected as of "
           "the signal session by the ensemble.",
           cadence="per_session", fresh="updated_at", use="caution",
           writers=("pcr_fetcher.py",),
           caveats=("Aggregated positioning, not an expiry/strike option chain or a forecast.",
                    "Same-session date alone does not establish intraday availability.")),

        _c("macro_asset_prices", "Macro series observations", "MarketContextObservation", ("date", "symbol"),
           "Named market-wide series supplying the ensemble's macro context.",
           cadence="per_session", fresh="fetched_at", use="caution",
           writers=("global_macro_fetcher.py", "mc_global_macro_fetcher.py",
                    "india_macro_fetcher.py", "market_regime_fetcher.py", "fii_dii_fetcher.py",
                    "pcr_fetcher.py", "preopen_fetcher.py", "mc_eco_calendar_fetcher.py",
                    "mc_earnings_fetcher.py", "mf_sector_flow_fetcher.py", "mmi_fetcher.py",
                    "nt_vix_fetcher.py"),
           caveats=("close is a storage slot, not a common unit: series include prices, "
                    "yields, percentages, flows and derived indicators.",
                    "Different markets close at different times; date joins alone do not "
                    "prove every series was available at an NSE decision cutoff.")),

        _c("mc_pricefeed_daily", "MoneyControl daily price context", "MarketContextObservation",
           ("symbol", "date"),
           "Captured price, valuation, delivery and momentum fields used as ensemble "
           "fallbacks when corresponding technical projection fields are missing.",
           cadence="per_session", use="caution", writers=("mc_pricefeed_fetcher.py",),
           caveats=("Vendor-derived metrics retain vendor definitions and units.",
                    "Fallback copies are not independent corroborating sources; a dated "
                    "snapshot is not proof of its availability before a historical decision.")),

        _c("mc_sector_earnings", "Current sector earnings context", "MarketContextObservation",
           ("sector_name",),
           "Latest sector earnings-growth aggregates used as ensemble context.",
           cadence="vendor_periodic", fresh="fetched_at", use="caution",
           writers=("mc_earnings_fetcher.py",),
           caveats=("Current sector snapshot without a historical period key. Its use on "
                    "historical training rows is not point-in-time certified.",)),

        _c("proprietary_scores_history", "Vendor score observations", "MarketContextObservation",
           ("symbol", "date", "source", "score_type"),
           "Dated provider scores pivoted into the ensemble's financial-distress and "
           "valuation inputs.",
           cadence="vendor_periodic", fresh="updated_at", use="caution",
           writers=("moneycontrol_fetcher.py", "mc_stockvitals_history_fetcher.py",
                    "tickertape_scorecard_fetcher.py"),
           caveats=("Preserve both source and score_type; score_value has no universal unit.",
                    "Vendor opinion is not an outcome label, calibrated probability or "
                    "independent measured edge.")),

        _c("sector_fo_sentiment", "Sector derivatives aggregates", "MarketContextObservation",
           ("sector", "date"),
           "Sector PCR and call/put open-interest aggregates used by the ensemble.",
           cadence="per_session", use="caution", writers=("sector_fo_proxy.py",),
           caveats=("symbol_count describes observed contributors, not the expected sector "
                    "universe. A populated aggregate does not establish completeness.",
                    "PCR is dimensionless; total_call_oi and total_put_oi retain the "
                    "upstream contract-count basis.")),

        _c("unified_recommendations", "Served recommendations", "Recommendation",
           ("symbol", "computed_at", "timeframe"),
           "The authoritative served signal: composite score, conviction bucket, action, "
           "entry zone, stop, targets, risk/reward and position size per timeframe.",
           cadence="daily", fresh="computed_at", lag=5.0, use="caution",
           writers=("unified_ranker.py",),
           forbidden=("trade_reasoning",),
           caveats=("`computed_at` is TEXT here and native TIMESTAMPTZ in "
                    "`confluence_signals` — cast before joining the two.",
                    "`trade_reasoning` is generated text: an explanation, never evidence.",
                    "`position_size_pct` derives from a meta-label whose raw value lives in "
                    "the history table, not here.")),

        _c("unified_recommendations_history", "Recommendation history", "Recommendation",
           ("symbol", "computed_at"),
           "The accumulating record of every served recommendation with its raw "
           "win-probability meta-label — the substrate for forward testing the ranker.",
           cadence="daily", fresh="computed_at", use="caution",
           writers=("unified_ranker.py",),
           forbidden=("win_probability",),
           caveats=("`win_probability` here is the raw meta-label behind "
                    "`position_size_pct`: a model output, not an input.",
                    "Kept separately from the serving table so backtests need not "
                    "reconstruct history from a table that is truncated by design.",)),

        _c("recommendation_log", "Published trade plans", "Recommendation",
           ("symbol", "signal_date", "timeframe", "source"),
           "One row per published BUY / STRONG_BUY plan: entry, published stop, targets T1-T3, "
           "the ratcheted trailing stop, lifecycle status and the graded outcome.",
           cadence="daily", fresh="signal_date", use="caution",
           writers=("scoring_engine.py", "technicalSignalsService.ts", "trailingStopUpdater.ts",
                    "signal_lifecycle.py", "outcome_resolver.py", "recPlanAlerts.ts"),
           forbidden=("outcome", "actual_return_pct", "trailing_stop"),
           caveats=("`stop_loss` is the PUBLISHED stop and is immutable after publication; the "
                    "ratchet lives in `trailing_stop` (AF-20261117-03). Grading uses "
                    "`stop_loss` as the initial stop.",
                    "Graded from the next session's OPEN (AF-20261117-12), with levels rescaled "
                    "to the back-adjusted price basis when a split or bonus falls inside the "
                    "window (AF-20261117-13 / AF-20261118-05).",
                    "`stop_alerted_at` / `target_alerted_at` are the first intraday touch of the stop / "
                    "target (AF-20261117-15; recorded without a Telegram message since AF-20261217-05), "
                    "and `stop_alerted_level` is the stop that fired; not outcomes.",
                    "Long-only: short setups are never written here.")),

        _c("call_attribution", "How each published Buy did, and why the misses missed", "SignalOutcome",
           ("symbol", "call_session", "horizon"),
           "One row per published Buy / Strong Buy whose window has closed: next-open entry, "
           "forward and excess return vs the same-session liquid universe, path statistics "
           "(MAE/MFE, stop and target touches) and ONE primary miss cause.",
           cadence="daily", fresh="computed_at", use="forbidden",
           writers=("call_attribution.py",),
           forbidden=("fwd", "excess", "mae", "mfe", "cause"),
           caveats=("Outcome-side end to end: every graded column is a label. Use it to decide "
                    "which part of the plan to change, never as a model input.",
                    "Fractions, not percents (`fwd`, `excess`, `mae`, `mfe`, `stop_dist`).",
                    "Cause shares are descriptive. A rule built on them ships only as a shadow arm "
                    "through ranker_challenger_gate.py (AF-20261119-06/-08).",
                    "Re-derived nightly from unified_recommendations_history + stock_ohlcv, so a "
                    "row can change when prices are repaired.",
                    "Always filter `horizon`: 5, 21 and 63 sessions grade the same published Buys, and 0 is the "
                    "intraday ranking before its emission gate, which users do not see while the gate is closed.")),

        _c("intraday_recommendations", "Intraday recommendations", "Recommendation",
           ("symbol", "computed_at"),
           "Within-session picks with their intraday risk state, entry price and size.",
           cadence="intraday", fresh="computed_at", lag=0.5, use="caution",
           writers=("intraday_ranker.py",),
           forbidden=("reasoning",),
           caveats=("Carries TWO timestamp columns (`computed_at` and `computed_ts`) that "
                    "share one semantic property — pick one and state which.",
                    "`reasoning` is generated text.")),

        _c("intraday_recommendations_history", "Intraday recommendation history", "Recommendation",
           ("symbol", "computed_at"),
           "Accumulating history of every 15-minute intraday ranker cycle, including the "
           "shadow screener score for ablation.",
           cadence="intraday", fresh="computed_at", lag=0.5, use="caution",
           writers=("intraday_ranker.py",),
           caveats=("`computed_at` is the cycle stamp; `cycle_at` is the session-aligned cycle.",
                    "`screener_score_shadow` is telemetry for shadow evaluation, not a live input.")),

        _c("intraday_recommendation_outcomes", "Intraday recommendation outcomes", "SignalOutcome",
           ("symbol", "computed_at"),
           "Same-session resolved outcomes for intraday recommendations: entry, stop/target "
           "touches, exit price, exit reason and realized PnL.",
           cadence="intraday", fresh="resolved_at", use="labels",
           writers=("intraday_outcome_resolver.py",),
           forbidden=("entry_price", "exit_price", "exit_reason", "day_high", "day_low",
                      "day_close", "pnl_pct", "outcome"),
           caveats=("Outcome-side end to end: every price and PnL column is a label or "
                    "post-entry path observation, never a feature.",)),

        _c("unified_signals", "Unified published signals", "TechnicalSignal",
           ("id",),
           "One of the four canonical signal tables: published directional signals with "
           "entry, target, stop loss, horizon, and lifecycle resolution.",
           cadence="daily", fresh="signal_date", use="caution",
           writers=("scoring_engine.py", "technical_analysis_engine.py", "signal_lifecycle.py"),
           forbidden=("ai_reasoning", "reasoning", "exit_price", "exit_reason", "status", "closed_at"),
           caveats=("`status`, `closed_at`, `exit_price`, and `exit_reason` are lifecycle "
                    "resolution outputs written by `signal_lifecycle.py` — never features.",
                    "`ai_reasoning` and `reasoning` are generated text, never evidence.")),

        _c("confluence_signals", "Confluence signals", "EngineScore",
           ("symbol", "computed_at"),
           "The multi-engine agreement score with the contributing screeners, their weights "
           "at scoring time, and the model probabilities that fed it.",
           cadence="every_15m", fresh="computed_at", lag=0.5, use="caution",
           writers=("confluenceEngine.ts",),
           forbidden=("trade_reasoning",),
           caveats=("The only engine score with a growing positive graded reading on this "
                    "platform — which is what makes it the ranker's load-bearing input.",
                    "`computed_at` here is native TIMESTAMPTZ, unlike the TEXT "
                    "`computed_at` on `unified_recommendations`: cast across the join.",
                    "`ml_breakout_probability` is filled only on rows before 2027-01, when its "
                    "model was unhooked because nothing read it; the legacy "
                    "`ml_trend_probability` schema field has no writer and is not exposed.",
                    "`screener_weights_json` records the weights AT SCORING TIME — applying "
                    "today's weights to an old row is a look-ahead bug.")),

        _c("engine_composite_scores", "Engine composite scores", "EngineScore",
           ("symbol", "date"),
           "The blended multi-engine composite per symbol and date with its engine-coverage "
           "count.",
           cadence="daily", fresh="computed_at", use="allowed",
           writers=("unified_ranker.py",),
           caveats=("Coverage count matters as much as the score: a composite built from two "
                    "engines is not comparable to one built from six.",)),

        _c("signal_outcomes", "Signal outcomes", "SignalOutcome",
           ("symbol", "signal_date", "horizon_days", "signal_source"),
           "The resolved result of each technical or confluence signal: entry, exit, "
           "horizon, return and label.",
           cadence="daily", fresh="computed_at", use="labels",
           writers=("outcome_resolver.py",),
           forbidden=("return_pct", "outcome", "exit_price", "max_return_pct", "check_date"),
           caveats=("LABELS ONLY. Two labelling rules coexist (`path_barrier`, "
                    "`terminal_pct2`): filter on `label_definition` before aggregating "
                    "accuracy — mixing them makes every rate meaningless.",
                    "`PENDING` rows have not elapsed and are not negative examples.",
                    "`is_suspect` flags rows whose underlying data was quarantined.")),

        _c("unified_signal_outcomes", "Unified signal outcomes", "SignalOutcome",
           ("symbol", "signal_date", "horizon_days"),
           "Outcomes for served signals with the exit reason that closed them — the "
           "forward-test surface for the ranker.",
           cadence="daily", fresh="computed_at", use="labels",
           writers=("outcome_resolver.py",),
           forbidden=("return_pct", "outcome", "exit_price", "check_date", "exit_reason"),
           caveats=("`exit_reason` separates rule exits from integrity exits: "
                    "`NO_ENTRY_PRICE` and `SUSPECT_DATA` rows are not labels.",
                    "`TIME_EXIT_PARTIAL` means the position did not close cleanly, so its "
                    "return is not directly comparable to a full exit.",)),

        _c("signal_excursions", "Signal excursions", "SignalExcursion",
           ("symbol", "signal_date", "horizon_days"),
           "MFE/MAE path statistics per signal and horizon, with days-to-each and whether "
           "the favourable move came first.",
           cadence="daily", fresh="computed_at", use="labels",
           writers=("outcome_resolver.py",),
           forbidden=("mfe_pct", "mae_pct"),
           caveats=("This is what makes a stop-loss or trailing-exit study possible: the "
                    "terminal return alone cannot tell you whether the trade was ever "
                    "viable.",
                    "`tb_label` is a triple-barrier label sharing the label-definition "
                    "property — it is not the same rule as `path_barrier`.",)),

        _c("screener_master", "Screener catalog", "Screener", ("scan_id",),
           "The catalog of vendor screeners with this platform's inferred sentiment, "
           "category, tier and classification confidence.",
           cadence="on_change", fresh="last_updated", use="caution",
           writers=("screener_catalog_enricher.py", "trendlyne_screener_discovery.py"),
           caveats=("Sentiment, category and tier are INFERRED by this platform: model "
                    "output about a vendor product, not vendor metadata.",
                    "A screener is a candidate generator, never evidence — the aggregate "
                    "momentum score derived from these no longer clears the USABLE bar.",)),

        _c("stock_scores", "Domain scores", "EngineScore", ("symbol", "timeframe"),
           "Per-domain score rows (technical, fundamental, ownership, ...) each with a "
           "classification and a confidence value.",
           cadence="on_write", fresh="last_updated", use="caution",
           writers=("scoring_engine.py",),
           forbidden=("confidence",),
           caveats=("Several rows per symbol — one per domain — so an ungrouped join "
                    "multiplies the parent row count.",
                    "`confidence` is a derived confidence value, not a calibrated "
                    "probability, and not an input.")),

        _c("live_screener_appearances", "Live screener appearances", "ScreenerAppearance",
           ("id",),
           "Every live surfacing event: which screener listed which symbol at which instant, "
           "with the price, change and volume at that moment.",
           cadence="every_15m", use="allowed",
           writers=("liveScreenerCollector.ts", "live_capitulation_screener.py"),
           caveats=("12.25M rows and growing: always bound a query by run_id or symbol.",
                    "`price` is the snapshot at surfacing time, not a session close.",
                    "There is no timestamp column on the row itself — time lives on the run, "
                    "so a time filter must join through it.")),

        _c("live_screener_outcomes", "Live screener outcomes", "ScreenerOutcome",
           ("appearance_id", "symbol"),
           "Forward returns attached to each appearance at surfacing time: the platform's "
           "largest pre-labelled dataset.",
           cadence="every_15m", fresh="appeared_at", use="labels",
           writers=("live_screener_resolver.py",),
           forbidden=("return_1d", "return_3d", "return_5d", "entry_price"),
           caveats=("LABELS ONLY — three horizons share one return property, distinguished "
                    "by the column name; never average them together.",
                    "The label is a forward return from the SURFACING price, so any "
                    "attribution belongs to the screener that surfaced it, not to an engine "
                    "that agreed.",
                    "Coverage is per-appearance and pre-computed, which is why the 3d/5d "
                    "columns are NULL for recent rows — those are not losses.",)),

        _c("job_heartbeat", "Job heartbeats", "JobRun", ("job_name",),
           "Per-job last status, last success, last error and run/failure counts. The "
           "operational truth behind every freshness claim.",
           cadence="continuous", fresh="last_success_at", use="forbidden",
           writers=("jobHeartbeat.ts", "pythonRunner.ts"),
           caveats=("`last_run_at` is the last ATTEMPT and `last_success_at` the last "
                    "SUCCESS — a job can run nightly, fail nightly, and still look alive by "
                    "the first column. Judge freshness on the second.",
                    "Operational metadata: useful for lineage, never a model feature.")),

        _c("data_quality_results", "Data-quality results", "DataQualityCheck", ("check_id",),
           "The latest result of each named validation check with its category, criticality "
           "and a detail string.",
           cadence="continuous", fresh="checked_at", use="forbidden",
           writers=("run_data_quality_checks.ts",),
           caveats=("`status` is stored lowercase (`pass`, `warn`), so a comparison against "
                    "'PASS' silently matches nothing.",
                    "A `warn` here is a real signal that some upstream writer misbehaved — "
                    "worth reading before trusting the affected table.")),

        _c("model_registry", "Model registry", "ModelArtifact", ("id",),
           "Every trained model version with its type, evaluation metrics, feature count, "
           "horizon and active flag.",
           cadence="on_training", fresh="trained_at", use="forbidden",
           writers=("ml_ensemble.py", "dl_engine.py", "online_learner.py"),
           caveats=("A registered model is not necessarily a serving one: promotion is gated "
                    "on holdout error plus a margin.",
                    "Metadata about a model, never a feature of the market.")),

        _c("feature_importance_log", "Feature importance log", "FeatureImportance", ("id",),
           "Per-model, per-run feature importance with rank — the audit trail behind which "
           "inputs a model actually used.",
           cadence="on_training", fresh="computed_at", use="forbidden",
           writers=("ml_ensemble.py",),
           caveats=("Two name columns exist (`model_name` and `feature_name`) that share one "
                    "property; read them by position, not by assumption.",
                    "Importance is model-internal: it is not a measure of market edge and "
                    "must not be used as a feature.",)),

        _c("factor_edge_history", "Factor edge ledger", "EdgeReading", 
           ("run_at", "table_name", "score_col", "horizon_days"),
           "The platform's own measurement ledger: rank-IC and hit-AUC per factor, regime "
           "and horizon, with the independent-observation count and a verdict.",
           cadence="on_grading", fresh="run_at", use="forbidden",
           writers=("factor_edge.py",),
           caveats=("READ `eff_dates` BEFORE the reading. Overlapping forward windows "
                    "inflate a correlation by roughly the horizon factor, and effective "
                    "dates are the guard that exposes it.",
                    "`verdict` values include the literal string `no edge` with a space, "
                    "and `n/a` — match them exactly.",
                    "`table_name` and `score_col` reuse the generic source/name properties: "
                    "this row is describing a COLUMN, not a table.",)),

        _c("market_endpoint_registry", "Endpoint discovery registry", "Endpoint", ("uid",),
           "3,408 verified market-data endpoints with provider, domain, scope, update "
           "frequency, required params and the template to call each one.",
           cadence="on_discovery", fresh="validated_at", use="forbidden",
           writers=("build_pg_registry.py (urls-explorer, outside this repo)",),
           caveats=("This is the MANDATORY FIRST STOP when a source stops returning data: a "
                    "'dead vendor' conclusion is not admissible until these endpoints have "
                    "been checked for an alternate route to the same information.",
                    "The registry is populated entirely outside this repository — grep-based "
                    "reasoning about it will come up empty."
                    )),

        _c("url_endpoints", "Consolidated endpoint templates", "Endpoint", ("id",),
           "830 consolidated endpoint templates carrying the feature targets each one can "
           "populate — the alternate-lookup index.",
           cadence="on_discovery", fresh="updated_at", use="forbidden",
           writers=("url_explorer.ingest",),
           caveats=("Use it via `python -m url_explorer.ingest --find-alternates` from "
                    "`src/server`, which is the sanctioned path.",
                    "`host` and `provider` are different grains of the same concept and "
                    "share one property here — read them by name.",)),
        # ── identity hub & vendor id crosswalk ────────────────────────────────
        _c("nse_stocks", "NSE listing snapshot", "Equity", ("symbol",),
           "One row per NSE ticker carrying ISIN, sector, industry, venue, index-membership "
           "flags, lot size and the vendor id cross-references (mcsymbol, trendlyne, "
           "tickertape, fincode, scripcode). The richest identity table in the database.",
           cadence="daily", fresh="last_updated", use="context",
           writers=("scripts/syncAllStockMappings.ts", "scripts/sync_mc_scid_map.py"),
           caveats=("NO SINGLE WRITER OWNS A ROW: the vendor-id columns, the sector/industry "
                    "columns, the surveillance flags and the index-membership flags are each "
                    "patched by a different job, each with its own `*_updated_at` stamp, so a "
                    "row is a merge of several ages.",
                    "`market_cap` is vendor-computed and its unit is NOT declared in the "
                    "schema (`market_cap` records `INR_or_crore_UNDECLARED`).",
                    "`is_asm`, `gsm_stage` and every `is_nifty*`/`is_midcap*` flag is a 0/1 "
                    "INTEGER, not a boolean.",
                    "Index-membership flags are current snapshots, not survivorship-free "
                    "history: they cannot reconstruct a past universe.")),

        _c("mc_scid_map", "Vendor scrip-code crosswalk", "ScripCodeMapping",
           ("scid", "symbol"),
           "Maps the vendor's private scid to the platform symbol and issuer name. Vendor "
           "tables reachable only by scid are joined through here.",
           cadence="on_discovery", use="context",
           writers=("scripts/sync_mc_scid_map.py",),
           caveats=("`resolved_at` records when the mapping was created, not when it was last "
                    "verified, so a mapping that has silently gone stale is indistinguishable "
                    "from a fresh one.",
                    "Uniqueness is not enforced (see the class caveat): a symbol->scid join "
                    "can fan out after a vendor scrip merge.")),



        _c("market_issuer", "Canonical issuer", "Issuer", ("issuer_key",),
           "Issuer identity keyed by a verified seven-character Indian ISIN issuer prefix when "
           "available, otherwise by an explicitly provisional exchange/symbol key.",
           cadence="on_change", fresh="recorded_at", use="context",
           writers=("semantic_identity.py",),
           caveats=("Never merge provisional symbol keys by name; absence of ISIN is an identity "
                    "gap, not permission to fuzzy-match.")),
        _c("market_instrument", "Canonical instrument", "Instrument", ("instrument_key",),
           "Stable instrument identity, normally keyed by full checksum-valid ISIN and owned by "
           "one canonical issuer.", cadence="on_change", fresh="recorded_at", use="context",
           writers=("semantic_identity.py",),
           caveats=("The instrument is distinct from an exchange listing: NSE and BSE listings "
                    "point to the same instrument when the ISIN agrees.")),
        _c("market_listing", "Canonical listing", "Listing", ("listing_key",),
           "One exchange/segment/symbol representation of an instrument with bitemporal validity.",
           cadence="on_change", fresh="recorded_at", use="context",
           writers=("semantic_identity.py",),
           caveats=("A symbol change creates a listing interval; it does not create a new issuer "
                    "or instrument when the ISIN remains stable.")),
        _c("market_identifier", "Provider identifier mapping", "ProviderIdentifier",
           ("mapping_key",),
           "Provider-qualified identifier mappings with confidence, validity, and explicit "
           "ambiguity status.", cadence="on_change", fresh="recorded_at", use="context",
           writers=("semantic_identity.py",),
           caveats=("Provider and scheme are part of identity. An ambiguous code is retained as "
                    "a gap and must never be resolved by query order or name similarity.")),
        _c("market_identifier_gap", "Identifier mapping gap", "ProviderIdentifier",
           ("provider", "scheme", "identifier_value"),
           "Queryable record of provider identifiers that could not be safely resolved.",
           cadence="on_discovery", fresh="last_seen", use="context",
           writers=("semantic_identity.py",)),


        _c("market_graph_node", "Instance graph node", "GraphNode", ("node_key",),
           "Canonical entity projection for graph traversal; normalized identity tables remain "
           "authoritative for issuer/instrument/listing resolution.", cadence="on_write",
           fresh="recorded_at", use="context", writers=("semantic_identity.py", "semantic_evidence.py")),
        _c("market_graph_edge", "Instance graph edge", "GraphEdge", ("assertion_key",),
           "Typed bitemporal assertions with source and availability metadata.",
           cadence="on_write", fresh="recorded_at", use="context",
           writers=("semantic_identity.py", "semantic_evidence.py")),
        _c("market_evidence", "Source evidence", "EvidenceRecord", ("evidence_key",),
           "Source material retained independently from claims and decision interpretations.",
           cadence="on_write", fresh="available_at", use="context",
           writers=("semantic_evidence.py",),
           caveats=("Candidate extraction is not verification; read quality_status before using "
                    "content as decision evidence.")),
        _c("market_claim", "Explicit market claim", "MarketClaim", ("claim_key",),
           "Typed claim with stance, method, status, and bitemporal availability.",
           cadence="on_write", fresh="available_at", use="context",
           writers=("semantic_evidence.py",),
           caveats=("A claim is not a fact until its status and supporting evidence say so.")),
        _c("market_claim_evidence", "Claim evidence link", "EvidenceRecord",
           ("claim_key", "evidence_key"),
           "Supports/opposes/context links from explicit claims to retained source evidence.",
           cadence="on_write", use="context", writers=("semantic_evidence.py",)),
        _c("market_decision_event", "Decision event", "DecisionEvent", ("decision_key",),
           "Append-only decision event carrying cutoff, versions, quality, watermarks, vetoes, "
           "and guardrails.", cadence="on_write", fresh="generated_at", use="context",
           writers=("unified_ranker.py",),
           caveats=("`score` is a ranking score, not a calibrated probability; `advisory` is not "
                    "the same as `publishable`.")),
        _c("market_decision_evidence", "Decision evidence", "DecisionEvent",
           ("decision_key", "evidence_key"),
           "Structured support, contradiction, context, and veto evidence for each decision.",
           cadence="on_write", fresh="available_at", use="context",
           writers=("unified_ranker.py", "semantic_evidence.py")),
        _c("market_decision_outcome", "Decision outcome", "DecisionOutcome",
           ("decision_key", "label_definition", "horizon_days"),
           "Realized outcome attached to a decision under an explicit label definition.",
           cadence="on_outcome", fresh="resolved_at", use="labels",
           writers=("outcome_resolver.py", "semantic_evidence.py"),
           forbidden=("entry_price", "exit_price", "return_pct", "mfe_pct", "mae_pct"),
           caveats=("Never aggregate across label definitions or treat PENDING as a negative "
                    "outcome.")),


        _c("market_data_contract", "Semantic data contract", "DataContract", ("contract_key",),
           "Versioned executable contract for dataset grain, timing, source, and allowed use.",
           cadence="on_change", fresh="updated_at", use="context",
           writers=("semantic_contracts.py",),
           caveats=("A contract describes safe use; it does not prove the producer is complete.")),
        _c("semantic_feature_definition", "Semantic feature definition", "FeatureDefinition",
           ("feature_key",),
           "Materialized authored feature/label contract with physical bindings and leakage rules.",
           cadence="on_change", fresh="updated_at", use="context",
           writers=("semantic_contracts.py",)),
        _c("market_data_watermark", "Data completeness watermark", "DataWatermark",
           ("dataset", "partition_key"),
           "Producer-published input/output completeness state, distinct from freshness.",
           cadence="per_run", fresh="recorded_at", use="context",
           writers=("semantic_evidence.py", "semantic_identity.py"),
           caveats=("A fresh latest row is not a complete partition; read completeness_status and "
                    "accepted/rejected counts.")),


        _c("screener_catalog", "Screener catalog", "Screener", ("screener_id", "source"),
           "Enriched screener catalog across Trendlyne, MoneyControl, and ET with inferred "
           "signal bias, category, horizon multiplier, and reliability tier.",
           cadence="on_discovery", fresh="fetched_at", use="context",
           writers=("screener_catalog_enricher.py", "trendlyne_screener_discovery.py",
                    "unified_ranker.py"),
           caveats=("`source` has historical casing drift (`trendlyne` vs `Trendlyne`) — "
                    "always join with `LOWER(source)`.",
                    "`signal_bias` is inferred/curated metadata; screener opinions are "
                    "never ground truth.",)),

        _c("telegram_report_log", "Telegram alert delivery log", "JobRun", ("id",),
           "Delivery log of outbound Telegram alerts and digests with timestamp, status, "
           "chunk count, and message text.",
           cadence="continuous", fresh="sent_at", use="forbidden",
           writers=("telegram.ts", "recPlanAlerts.ts"),
           caveats=("Operational delivery log, never a market feature.",)),

    )
