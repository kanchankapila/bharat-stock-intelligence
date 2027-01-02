#!/usr/bin/env python3
"""
Validated endpoint registry for extra data ingestion.

The root ai_endpoint_memory.json is a discovery catalogue, not a fetch plan. This
module validates that catalogue, persists registry metadata for auditability, and
exposes only parser-ready endpoints to the existing extra_endpoints_fetcher path.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from collections import Counter, defaultdict
import json
import os
from pathlib import Path
from typing import Any
from urllib.parse import parse_qsl, quote, urlsplit, urlunsplit


REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_MEMORY_PATH = REPO_ROOT / "ai_endpoint_memory.json"
DEFAULT_REFERENCE_PATHS = (
    REPO_ROOT / "src" / "server" / "urls_sample.json",
    Path("D:/Github/urls-explorer/urls_sample.txt"),
)

STOCK_FIELD_PARAMS = {
    "symbol": "symbol",
    "symbolName": "symbol",
    "exchangeSymbol": "symbol",
    "scId": "mcsymbol",
    "sc_id": "mcsymbol",
    "sc_did": "mcsymbol",
    "scDid": "mcsymbol",
    "companyid": "companyid",
    "companyId": "companyid",
    "sid": "stockid",
    "stockid": "stockid",
    "stockID": "stockid",
    "tlid": "tlid",
    "fincode": "fincode",
    "scripcode": "scripcode",
    "cocode": "cocode",
    "coCode": "cocode",
}


class ReferenceValueIndex:
    def __init__(self) -> None:
        self._values: dict[tuple[str, ...], Counter[str]] = defaultdict(Counter)
        self._query_values: dict[tuple[str, ...], list[dict[str, str]]] = defaultdict(list)

    def add_url(self, url: str, provider: str | None = None) -> None:
        parsed = urlsplit(url)
        host = parsed.netloc.lower()
        path = _normalize_path(parsed.path)
        path_name = _path_name(parsed.path)
        provider_key = _provider_key(provider)
        query_values: dict[str, str] = {}
        for key, value in parse_qsl(parsed.query, keep_blank_values=True):
            normalized_value = value.strip()
            if normalized_value.lower() == "default":
                continue
            query_values[key] = normalized_value
            for index_key in (
                ("provider_host_path", provider_key, host, path, key),
                ("host_path", host, path, key),
                ("provider_path_name", provider_key, path_name, key),
                ("path_name", path_name, key),
                ("provider_param", provider_key, key),
                ("param", key),
            ):
                self._values[index_key][normalized_value] += 1
        if query_values:
            for index_key in (
                ("provider_host_path", provider_key, host, path),
                ("host_path", host, path),
                ("provider_path_name", provider_key, path_name),
                ("path_name", path_name),
            ):
                self._query_values[index_key].append(query_values)

    def sample_query_values(self, provider: str | None, url: str) -> dict[str, str]:
        parsed = urlsplit(url)
        host = parsed.netloc.lower()
        path = _normalize_path(parsed.path)
        path_name = _path_name(parsed.path)
        provider_key = _provider_key(provider)
        for index_key in (
            ("provider_host_path", provider_key, host, path),
            ("host_path", host, path),
            ("provider_path_name", provider_key, path_name),
            ("path_name", path_name),
        ):
            examples = self._query_values.get(index_key)
            if examples:
                return examples[0]
        return {}

    def sample_value(self, provider: str | None, url: str, param: str) -> str | None:
        parsed = urlsplit(url)
        host = parsed.netloc.lower()
        path = _normalize_path(parsed.path)
        path_name = _path_name(parsed.path)
        provider_key = _provider_key(provider)
        for index_key in (
            ("provider_host_path", provider_key, host, path, param),
            ("host_path", host, path, param),
            ("provider_path_name", provider_key, path_name, param),
            ("path_name", path_name, param),
            ("provider_param", provider_key, param),
            ("param", param),
        ):
            value = _only_value(self._values.get(index_key))
            if value is not None:
                return value
        return None


@dataclass(frozen=True)
class EndpointDefinition:
    name: str
    url_template: str
    scope: str
    required_ids: tuple[str, ...]
    source: str
    provider: str
    category: str
    http_method: str = "GET"
    data_format: str = "JSON"
    feature_targets: tuple[str, ...] = field(default_factory=tuple)
    raw_id: str | None = None
    enabled: bool = False
    parser_ready: bool = False
    validation_status: str = "valid"
    validation_errors: tuple[str, ...] = field(default_factory=tuple)

    def required_ids_json(self) -> str:
        return json.dumps(list(self.required_ids), sort_keys=True)

    def feature_targets_json(self) -> str:
        return json.dumps(list(self.feature_targets), sort_keys=True)

    def validation_errors_json(self) -> str:
        return json.dumps(list(self.validation_errors), sort_keys=True)


_EQ = "https://equisense.ai/api/v1/"
_EQ_OWN = "Ownership & Institutional Holdings"
_EQ_FIN = "Fundamental Financials & Valuation"
_EQ_PX = "Price & Technical Charts"
_EQ_NEWS = "News, Filings & AI Sentiment"
_EQ_DISC = "Screener & Quantitative Discovery"
_EQ_ACT = "Corporate Actions & Governance"


def _eq(name, path, ids, category, targets=(), scope=None, method="GET"):
    """Catalog-only Equisense entry (2026-12-12): never enabled, so the extra-endpoints fetcher
    skips it. Anonymous, ISIN-keyed. robots.txt opens only the families listed in
    EQUISENSE_ROBOTS_ALLOWED; the rest sit under `Disallow: /api/`."""
    return EndpointDefinition(
        name=f"equisense_{name}", url_template=_EQ + path,
        scope=scope or ("stock" if ids else "market"), required_ids=tuple(ids),
        source="curated_extra", provider="Equisense", category=category,
        http_method=method, feature_targets=tuple(targets), enabled=False, parser_ready=False,
    )


EQUISENSE_ROBOTS_ALLOWED = frozenset({
    "equisense_quote", "equisense_surveillance", "equisense_snapshot", "equisense_overview_cached",
    "equisense_revenue_mix", "equisense_shareholdings", "equisense_pead", "equisense_delivery",
    "equisense_big_bulls_stock", "equisense_concalls_streaming", "equisense_concalls_today",
    "equisense_concall_last", "equisense_chart_6m",
})

EQUISENSE_ENDPOINTS: tuple[EndpointDefinition, ...] = (
    _eq("quote", "stock/quote?isin={isin}", ("isin",), _EQ_PX, ("last_price", "day_high", "day_low", "volume", "market_cap")),
    _eq("surveillance", "stock/surveillance?isin={isin}", ("isin",), _EQ_ACT, ("exchange",)),
    _eq("snapshot", "company/snapshot?isin={isin}&tab=overview", ("isin",), _EQ_FIN, ("pe_ratio", "pb_ratio", "market_cap")),
    _eq("overview_cached", "company-overview/cached?isin={isin}", ("isin",), _EQ_FIN, ("pe_ratio", "revenue", "net_income", "debt_to_equity")),
    _eq("revenue_mix", "company-overview/revenue-mix?isin={isin}", ("isin",), _EQ_FIN, ("revenue",)),
    _eq("expectations", "company-overview/expectations?isin={isin}", ("isin",), "Analyst Estimates & Price Targets", ("eps_estimate", "target_price")),
    _eq("shareholdings", "shareholdings/{isin}", ("isin",), _EQ_OWN, ("promoter_holding", "pledged_pct", "fii_net_flow", "dii_net_flow")),
    _eq("pead", "results/{isin}/pead", ("isin",), _EQ_FIN, ("eps_estimate", "announcement_date")),
    _eq("delivery", "prices/{isin}/delivery", ("isin",), _EQ_PX, ("delivery_pct", "volume")),
    _eq("chart_6m", "chart/{isin}?period=6M&indicators=sma20,sma50,sma200&corporateActions=true", ("isin",), _EQ_PX, ("ohlc_vector", "vwap")),
    _eq("chart_1y", "chart/{isin}?period=1Y&indicators=sma20,sma50,sma200&corporateActions=true", ("isin",), _EQ_PX, ("ohlc_vector",)),
    _eq("big_bulls_stock", "big-bulls/stock/{isin}", ("isin",), _EQ_OWN, ("fii_net_flow", "dii_net_flow")),
    _eq("big_bulls_changes", "big-bulls/changes?days=45&limit=300&side=ALL", (), _EQ_OWN, ("fii_net_flow", "dii_net_flow")),
    _eq("bulk_deals", "equities/info/bulk-deals/{isin}", ("isin",), _EQ_OWN, ("volume",)),
    _eq("block_deals", "block-deals/by-isin/{isin}", ("isin",), _EQ_OWN, ("volume",)),
    _eq("insider_trading", "equities/info/insider-trading/{isin}", ("isin",), _EQ_ACT),
    _eq("sast_trading", "equities/info/sast-trading/{isin}?limit=200", ("isin",), _EQ_ACT),
    _eq("events_result", "events?type=RESULT&startTime={start_ms}&endTime={end_ms}&pageSize=1000&sort=asc&excludeCompleted=true&whole=true&page=1", (), _EQ_ACT, ("announcement_date",), method="POST"),
    _eq("discover", "discover", (), _EQ_DISC),
    _eq("discover_taxonomy", "discover/taxonomy", (), _EQ_DISC),
    _eq("results_glance", "discover/results/glance?page=0&pageSize=20&quarter={quarter}&fy={fy}", (), _EQ_FIN, ("revenue", "net_income")),
    _eq("results_glance_stats", "discover/results/glance/stats?quarter={quarter}&fy={fy}", (), _EQ_FIN),
    _eq("filings_glance", "discover/filings/glance?kind={kind}&page=0&pageSize=20", (), _EQ_NEWS, ("headline", "announcement_date")),
    _eq("filings_glance_theme", "discover/filings/glance?kind=theme&page=0&pageSize=20&theme={theme}", (), _EQ_NEWS, ("headline", "announcement_date")),
    _eq("concalls", "concalls?page=0&pageSize=20&board={board}&quarter={quarter}&fy={fy}", (), _EQ_NEWS, ("sentiment_score", "headline")),
    _eq("concalls_streaming", "concalls/streaming", (), _EQ_NEWS),
    _eq("concalls_today", "concalls/today", (), _EQ_NEWS),
    _eq("concall_last", "concall/last?symbol={symbol}", ("symbol",), _EQ_NEWS, ("sentiment_score", "headline")),
    _eq("smart_money_recent", "smart-money/recent?source={source}&days=14&page=0&pageSize=30", (), _EQ_OWN, ("fii_net_flow", "dii_net_flow")),
    _eq("top_gainers", "stock/top-gainers?limit=50", (), _EQ_DISC, ("rank", "last_price")),
    _eq("technical_patterns", "technicals/patterns?detected=true&page=0&pageSize=30&sort=RECENT&timeframe=DAILY&confirmed=true", (), _EQ_PX, ("breakout_flag", "momentum_score")),
    _eq("technical_screener", "technicals/screener?page=0&pageSize=30&sort=TURNOVER", (), _EQ_DISC, ("rank", "momentum_score")),
    _eq("alert_tags_highlights", "alert-tags/highlights", (), _EQ_NEWS),
)


_CM = "https://equitypanditfinancial.cmots.com/api/"
_EP = "https://uapi.equitypandit.com/serve/api/v1/"


def _cm(name, base, path, ids, category, targets=(), scope=None):
    """Catalog-only EquityPandit / CMOTS entry (2026-12-22). Anonymous GET, no key, keyed on `cocode`.

    `cocode` is the vendor's company code (`coCode` in `_EP`market-scans/stocks; the `{cocode}` segment of every
    CMOTS route). It is NOT an NSE symbol: resolve it from the symbol through `scripts/stocklist.json` /
    `src/data/stocklist.ts` (`cocode`, proven by ISIN on `CompBackground`), never by convention. Never enabled:
    no reader names these fields yet (data-sources.md, 'Collect only what something reads')."""
    return EndpointDefinition(
        name=f"cmots_{name}", url_template=base + path,
        scope=scope or ("stock" if ids else "market"), required_ids=tuple(ids),
        source="curated_extra", provider="EquityPandit/CMOTS", category=category,
        feature_targets=tuple(targets), enabled=False, parser_ready=False,
    )


_CM_FIN = "Fundamental Financials & Valuation"
_CM_PX = "Price & Technical Charts"
_CM_OWN = "Ownership & Institutional Holdings"
_CM_ACT = "Corporate Actions & Governance"
_CM_META = "General Market Metadata"

CMOTS_ENDPOINTS: tuple[EndpointDefinition, ...] = (
    _cm("stock_list", _EP, "market-scans/stocks?perPage=100&currentPage={page}", (), _CM_META, ("cocode",)),
    _cm("stock_detail", _EP, "market-scans/stocks/{cocode}", ("cocode",), _CM_PX, ("technical_rating",)),
    _cm("ratings", _EP, "market-scans/stocks/{cocode}/ratings", ("cocode",), _CM_FIN, ("fundamental_rating", "technical_rating")),
    _cm("pivot_calculator", _EP, "explore/pivot-calculator/{cocode}", ("cocode",), _CM_PX, ("pivot_levels",)),
    _cm("corpevent_summary", _EP, "announcements/get-corpevent-summary?cocode={cocode}", ("cocode",), _CM_ACT),
    _cm("corpevent_details", _EP, "announcements/get-corpevent-details?currentPage=1&corpact_id={corpact_id}&cocode={cocode}",
        ("cocode", "corpact_id"), _CM_ACT, ("announcement_date",)),
    _cm("most_active_volume", _CM, "MostActiveToppers/nse/nifty/volume/15", (), _CM_PX, ("volume",)),
    _cm("price_5y_daily", _CM, "PricechartData/h/{cocode}/nse/y/5", ("cocode",), _CM_PX, ("ohlc_vector",)),
    _cm("price_3m_nse", _CM, "PricechartData/h/{cocode}/nse/M/3", ("cocode",), _CM_PX, ("ohlc_vector",)),
    _cm("price_3m_bse", _CM, "PricechartData/h/{cocode}/bse/M/3", ("cocode",), _CM_PX, ("ohlc_vector",)),
    _cm("price_15d", _CM, "PricechartData/h/{cocode}/nse/d/15", ("cocode",), _CM_PX, ("ohlc_vector",)),
    _cm("quarterly_results_standalone", _CM, "QuarterlyResults/{cocode}/44/S", ("cocode",), _CM_FIN, ("revenue", "net_income")),
    _cm("quarterly_results_consolidated", _CM, "QuarterlyResults/{cocode}/44/C", ("cocode",), _CM_FIN, ("revenue", "net_income")),
    _cm("profit_loss_standalone", _CM, "ProftandLoss/{cocode}/S", ("cocode",), _CM_FIN, ("revenue", "net_income")),
    _cm("profit_loss_consolidated", _CM, "ProftandLoss/{cocode}/C", ("cocode",), _CM_FIN, ("revenue", "net_income")),
    _cm("balance_sheet_standalone", _CM, "Balancesheet/{cocode}/S", ("cocode",), _CM_FIN, ("debt_to_equity",)),
    _cm("balance_sheet_consolidated", _CM, "Balancesheet/{cocode}/C", ("cocode",), _CM_FIN, ("debt_to_equity",)),
    _cm("cash_flow_standalone", _CM, "CashFlow/{cocode}/standalone", ("cocode",), _CM_FIN, ("capex", "fcf")),
    _cm("cash_flow_consolidated", _CM, "CashFlow/{cocode}/consolidated", ("cocode",), _CM_FIN, ("capex", "fcf")),
    _cm("shareholding_summary", _CM, "ShareHoldPatternSummary/{cocode}", ("cocode",), _CM_OWN, ("promoter_holding",)),
    _cm("shareholding_pattern", _CM, "ShareHoldPattern/{cocode}", ("cocode",), _CM_OWN, ("promoter_holding",)),
    _cm("funds_holdings", _CM, "FundsHoldings/{cocode}/10", ("cocode",), _CM_OWN, ("mf_holding_pct",)),
    _cm("company_background", _CM, "CompBackground/{cocode}", ("cocode",), _CM_ACT),
    _cm("board_of_directors", _CM, "BoardOfDirectors/{cocode}", ("cocode",), _CM_ACT),
    _cm("indices", _CM, "Indices", (), _CM_META),
)

CURATED_EXTRA_ENDPOINTS: tuple[EndpointDefinition, ...] = (
    EndpointDefinition(
        name="marketservices_shareholding",
        url_template="https://marketservices.indiatimes.com/marketservices/shareholding?companyid={companyid}",
        scope="stock",
        required_ids=("companyid",),
        source="curated_extra",
        provider="Indiatimes",
        category="Ownership & Institutional Holdings",
        feature_targets=(
            "ext_fii_holding_pct",
            "ext_dii_holding_pct",
            "ext_fii_qoq_chg",
            "ext_dii_qoq_chg",
        ),
        enabled=True,
        parser_ready=True,
    ),
    EndpointDefinition(
        name="mfapps_mfsInvestingInStock",
        url_template="https://mfapps.indiatimes.com/Ulip/mfsInvestingInStock.htm?pagesize=25&sortby=numberOfSharesHeld&companyid={companyid}&marketcap=&callback=ajaxResponse&pageno=1",
        scope="stock",
        required_ids=("companyid",),
        source="curated_extra",
        provider="Indiatimes",
        category="Ownership & Institutional Holdings",
        enabled=True,
        parser_ready=True,
    ),
    EndpointDefinition(
        name="et_companypagedata",
        url_template="https://json.bselivefeeds.indiatimes.com/ET_Community/companypagedata?companyid={companyid}",
        scope="stock",
        required_ids=("companyid",),
        source="curated_extra",
        provider="Indiatimes",
        category="Fundamental Financials & Valuation",
        enabled=True,
        parser_ready=True,
    ),
    EndpointDefinition(
        name="et_bsensejson",
        url_template="https://json.bselivefeeds.indiatimes.com/ET_Community/bsensejson?companyid={companyid}",
        scope="stock",
        required_ids=("companyid",),
        source="curated_extra",
        provider="Indiatimes",
        category="Price & Technical Charts",
        enabled=True,
        parser_ready=True,
    ),
    EndpointDefinition(
        name="trading80_header_info",
        url_template="https://frapi.trading80.com/stocks_stocksid/header_info?sid={stockid}&exchange=0",
        scope="stock",
        required_ids=("stockid",),
        source="curated_extra",
        provider="Trading80",
        category="Screener & Quantitative Discovery",
        feature_targets=(
            "ext_t80_tech_score",
            "ext_t80_quality_rank",
            "ext_t80_valuation_rank",
            "ext_t80_financial_pts",
        ),
        enabled=True,
        parser_ready=True,
    ),
    EndpointDefinition(
        name="trading80_technical_card",
        url_template="https://www.trading80.com/technical_card/getCardInfo?sid={stockid}&se=bse&cardlist=sectPrice_techScore,sectPrice_indiScale,sectIndigraph_graph,sectMacd_macd_w,sectMacd_macd_m,sectRsi_rsi_w,sectRsi_rsi_m,sectBb_bb_w,sectBb_bb_m,sectMa_ma_w,sectKst_kst_w,sectKst_kst_m,sectDow_dow_w,sectDow_dow_m,sectObv_obv_w,sectObv_obv_m",
        scope="stock",
        required_ids=("stockid",),
        source="curated_extra",
        provider="Trading80",
        category="Price & Technical Charts",
        enabled=True,
        parser_ready=True,
    ),
    EndpointDefinition(
        name="marketsmojo_quality_vcard",
        url_template="https://frapi.marketsmojo.com/stocks_quality/vcardinfo?sid={stockid}",
        scope="stock",
        required_ids=("stockid",),
        source="curated_extra",
        provider="MarketsMojo",
        category="Fundamental Financials & Valuation",
        enabled=True,
        parser_ready=True,
    ),
    EndpointDefinition(
        name="marketsmojo_thingsknow",
        url_template="https://frapi.marketsmojo.com/Stocks_Thingsknow/thingsknow?sid={stockid}&exchange=0",
        scope="stock",
        required_ids=("stockid",),
        source="curated_extra",
        provider="MarketsMojo",
        category="News, Filings & AI Sentiment",
        enabled=True,
        parser_ready=True,
    ),
    EndpointDefinition(
        name="marketsmojo_return_contribution",
        url_template="https://frapi.marketsmojo.com/stocks_Stocksid/returnContri_info?se=&cardlist=&period=&alphabet=&sid={stockid}&stockID={stockid}&exchange=0&",
        scope="stock",
        required_ids=("stockid",),
        source="curated_extra",
        provider="MarketsMojo",
        category="Price & Technical Charts",
        enabled=True,
        parser_ready=True,
    ),
    EndpointDefinition(
        name="marketsmojo_header_info",
        url_template="https://frapi.marketsmojo.com/stocks_stocksid/header_info?sid={stockid}&exchange=0",
        scope="stock",
        required_ids=("stockid",),
        source="curated_extra",
        provider="MarketsMojo",
        category="Screener & Quantitative Discovery",
        feature_targets=(
            "ext_mojo_quality_rank",
            "ext_mojo_valuation_rank",
            "ext_mojo_financial_pts",
        ),
        enabled=True,
        parser_ready=True,
    ),
    EndpointDefinition(
        name="marketsmojo_marketaction",
        url_template="https://frapi.marketsmojo.com/market_marketaction/getData?",
        scope="market",
        required_ids=(),
        source="curated_extra",
        provider="MarketsMojo",
        category="General Market Metadata",
        enabled=True,
        parser_ready=True,
    ),
    EndpointDefinition(
        name="trading80_call_alerts",
        url_template="https://frapi.trading80.com/callsapi/getCallAlerts?w=yes",
        scope="market",
        required_ids=(),
        source="curated_extra",
        provider="Trading80",
        category="Screener & Quantitative Discovery",
        enabled=True,
        parser_ready=True,
    ),
    # Live-verified 2026-07-30 against updated_urls.json's captured URL (real high-delivery
    # alert data, dated the prior trading session). Promoted from the old explore_mc_tl.py's
    # build_stockedge_urls(), which already validated this one is market-wide (no per-stock
    # StockEdge ID needed -- StockEdge uses its own opaque numeric ID, unrelated to
    # stocklist.json's stockid/companyid fields, so per-stock StockEdge endpoints from that
    # same script are deliberately NOT promoted here without a real symbol->StockEdge-id
    # resolver). 3 of the 6 candidate StockEdge market-wide URLs 404'd live and were dropped;
    # this is the one that returned real, current data.
    # Off since 2027-01-02 (owner): StockEdge's terms forbid automated access, and NSE's own file
    # (nse_universe_history.deliv_qty) gives the same figure for every stock.
    EndpointDefinition(
        name="stockedge_high_delivery_qty",
        url_template="https://api.stockedge.com/Api/WidgetsApi/GetHighDeliveryQuantityStocks?lang=en",
        scope="market",
        required_ids=(),
        source="curated_extra",
        provider="StockEdge",
        category="Screener & Quantitative Discovery",
        enabled=False,
        parser_ready=False,
    ),
    # Live-verified 2026-07-30 against updated_urls.json's captured InvestSights URLs. Unlike
    # Trading80/MarketsMojo/StockEdge, InvestSights resolves stocks directly by plain NSE symbol
    # (confirmed via its own /symbols/resolve/{symbol} endpoint) -- no opaque per-provider ID
    # needed, so these template cleanly off stocklist.json's existing `symbol` field.
    EndpointDefinition(
        name="investsights_score",
        url_template="https://investsights.in/api/v2/stocks/{symbol}/score?",
        scope="stock",
        required_ids=("symbol",),
        source="curated_extra",
        provider="InvestSights",
        category="Screener & Quantitative Discovery",
        feature_targets=("ext_is_overall_score", "ext_is_percentile_rank"),
        enabled=True,
        parser_ready=True,
    ),
    EndpointDefinition(
        name="investsights_pe_band",
        url_template="https://investsights.in/api/v2/market/pe-band/{symbol}?days=1095",
        scope="stock",
        required_ids=("symbol",),
        source="curated_extra",
        provider="InvestSights",
        category="Fundamental Financials & Valuation",
        enabled=True,
        parser_ready=True,
    ),
    EndpointDefinition(
        name="investsights_dcf_valuation",
        url_template="https://investsights.in/api/v2/fundamentals/{symbol}/dcf-valuation",
        scope="stock",
        required_ids=("symbol",),
        source="curated_extra",
        provider="InvestSights",
        category="Fundamental Financials & Valuation",
        enabled=True,
        parser_ready=True,
    ),
    EndpointDefinition(
        name="investsights_growth_metrics",
        url_template="https://investsights.in/api/v2/fundamentals/{symbol}/growth-metrics?period=annual&limit=1",
        scope="stock",
        required_ids=("symbol",),
        source="curated_extra",
        provider="InvestSights",
        category="Fundamental Financials & Valuation",
        enabled=True,
        parser_ready=True,
    ),
    EndpointDefinition(
        name="investsights_pros_cons",
        url_template="https://investsights.in/api/v2/fundamentals/{symbol}/pros-cons?",
        scope="stock",
        required_ids=("symbol",),
        source="curated_extra",
        provider="InvestSights",
        category="News, Filings & AI Sentiment",
        enabled=True,
        parser_ready=True,
    ),
    # MOVED 2026-11-13 (AF-20261107-09): the three api.tapetide.com/api/v1/companies/{symbol}/{score,
    # analyst-ratings,forecasts} routes now 404/401. The site's own stock page data answers anonymously
    # and carries all three sections (sections.score / analystRatings / forecasts), so the three entries
    # share ONE url (one request per stock) and extra_endpoints_fetcher splits it with sveltekit_data.
    # Live-verified 2026-07-30 against updated_urls.json's captured Tapetide URLs. Also resolves
    # directly by plain NSE symbol, no ID mapping needed. Tapetide's ai-chat.tapetide.com
    # sub-endpoints (insights, documents) require auth (401 "Authentication required" live) and
    # are deliberately NOT promoted here.
    EndpointDefinition(
        name="tapetide_score",
        url_template="https://tapetide.com/stocks/{symbol}/__data.json",
        scope="stock",
        required_ids=("symbol",),
        source="curated_extra",
        provider="Tapetide",
        category="Screener & Quantitative Discovery",
        feature_targets=("ext_tt_score",),
        enabled=True,
        parser_ready=True,
    ),
    EndpointDefinition(
        name="tapetide_analyst_ratings",
        url_template="https://tapetide.com/stocks/{symbol}/__data.json",
        scope="stock",
        required_ids=("symbol",),
        source="curated_extra",
        provider="Tapetide",
        category="Analyst Estimates & Price Targets",
        enabled=True,
        parser_ready=True,
    ),
    EndpointDefinition(
        name="tapetide_forecasts",
        url_template="https://tapetide.com/stocks/{symbol}/__data.json",
        scope="stock",
        required_ids=("symbol",),
        source="curated_extra",
        provider="Tapetide",
        category="Analyst Estimates & Price Targets",
        enabled=True,
        parser_ready=True,
    ),
    # Round 3 (2026-07-30, same day): live-tested ALL 437 unique URL shapes in updated_urls.json
    # (not just a sample) at the user's request. Most of the remaining untested surface turned
    # out to be either already covered (trendlyne.com's ~35 fundamentals/json-screener/{id} paths
    # are the exact same screenpk values trendlyne_screener_discovery.py already syncs via
    # kayal.trendlyne.com -- confirmed live by cross-referencing 6 sampled ids against the real
    # trendlyne_screeners table; trendlyne.com's overview-second-part/fundamental-profile/
    # adv-technical-analysis/price-performance-analysis are already fetched verbatim by
    # trendlyne_overview_fetcher.py/trendlyne_adv_tech_fetcher.py/trendlyne_price_analysis_fetcher.py;
    # sector-industry-analysis/global-indices-analysis are already fetched by sync_tl_index_map.py)
    # or genuinely unreachable (www.ndtvprofit.com, ticker.finology.in -- 403 even with full
    # browser headers; api.niftytrader.in -- 404, a retired subdomain, www.niftytrader.in/api/niftytrader is
    # the live one and already used elsewhere; www.moneycontrol.com/mc/widget/* -- returns HTML
    # server-rendered fragments, not a real JSON API). The handful below are the ones that
    # survived: genuinely new data, not already fetched anywhere, live-verified working.
    EndpointDefinition(
        name="marketsmojo_stock_picks_history",
        url_template="https://frapi.marketsmojo.com/optimizer_Portfoliodignostic/getMojostocksHist",
        scope="market",
        required_ids=(),
        source="curated_extra",
        provider="MarketsMojo",
        category="Screener & Quantitative Discovery",
        enabled=True,
        parser_ready=True,
    ),
    EndpointDefinition(
        name="marketsmojo_results_corner",
        url_template="https://frapi.marketsmojo.com/market_resultscorner/getStockResult",
        scope="market",
        required_ids=(),
        source="curated_extra",
        provider="MarketsMojo",
        category="Fundamental Financials & Valuation",
        enabled=True,
        parser_ready=True,
    ),
    # Tickertape's per-stock id here is tickertape_sid (already in stocklist.json, e.g. "RELI"
    # for RELIANCE) -- distinct from tapetide_score's use of the plain NSE `symbol` above.
    EndpointDefinition(
        name="tickertape_financials_income",
        url_template="https://api.tickertape.in/stocks/financials/income/{tickertape_sid}/annual/normal",
        scope="stock",
        required_ids=("tickertape_sid",),
        source="curated_extra",
        provider="Tickertape",
        category="Fundamental Financials & Valuation",
        enabled=True,
        parser_ready=True,
    ),
    EndpointDefinition(
        name="tickertape_estimates_history",
        url_template="https://api.tickertape.in/stocks/estimates/history/{tickertape_sid}",
        scope="stock",
        required_ids=("tickertape_sid",),
        source="curated_extra",
        provider="Tickertape",
        category="Analyst Estimates & Price Targets",
        enabled=True,
        parser_ready=True,
    ),
    # Market-wide (no sids param) -- 659,545 total bulk/block deal records live-verified,
    # a materially richer feed than what block_deal_fetcher.py's NSE-sourced daily pull captures.
    EndpointDefinition(
        name="tickertape_deals",
        url_template="https://analyze.api.tickertape.in/stocks/deals",
        scope="market",
        required_ids=(),
        source="curated_extra",
        provider="Tickertape",
        category="Ownership & Institutional Holdings",
        enabled=True,
        parser_ready=True,
    ),
    EndpointDefinition(
        name="trendlyne_market_insight",
        url_template="https://trendlyne.com/equity/api/market-insight/",
        scope="market",
        required_ids=(),
        source="curated_extra",
        provider="Trendlyne",
        category="News, Filings & AI Sentiment",
        enabled=True,
        parser_ready=True,
    ),
    EndpointDefinition(
        name="trendlyne_mf_home",
        url_template="https://trendlyne.com/mutual-fund/getMFhome/",
        scope="market",
        required_ids=(),
        source="curated_extra",
        provider="Trendlyne",
        category="General Market Metadata",
        enabled=True,
        parser_ready=True,
    ),
    # Round 4 (2026-08-03): promoted from the urls.txt field-analysis pass
    # (docs/url_explorer/DATA_CATEGORIZATION_AND_USAGE.md) -- all live-verified with real
    # requests (no TLS impersonation needed, unlike ndtvprofit.com/MoneyControl) before being
    # added here. The deeper "which superstar investor entered/exited THIS stock" signal is
    # NOT here -- that needs a list->per-investor fan-out this registry's simple
    # market/stock scopes can't express, so it's a standalone fetcher instead:
    # investsights_investor_activity_fetcher.py -> superstar_investor_activity table.
    EndpointDefinition(
        name="tickertape_mmi",
        url_template="https://api.tickertape.in/mmi/now",
        scope="market",
        required_ids=(),
        source="curated_extra",
        provider="Tickertape",
        category="General Market Metadata",
        # India's best-known retail-sentiment gauge (analogous to CNN's Fear & Greed Index) --
        # confirmed via grep absent from this codebase/frontend before this addition. One call
        # returns the current indicator plus lastDay/lastWeek/lastMonth snapshots, so no
        # separate historical fetch is needed for a simple trend sparkline.
        enabled=True,
        parser_ready=True,
    ),
    EndpointDefinition(
        name="mc_deals_insight_top_investor",
        url_template="https://api.moneycontrol.com/mcapi/v1/deals/insight?start=0&limit=9&value=value&range=1W&action=buy&dealsType=topInvestor",
        scope="market",
        required_ids=(),
        source="curated_extra",
        provider="MoneyControl",
        category="Ownership & Institutional Holdings",
        # Richer counterparty/sector/value detail (boughtBy, dealValue, dealsCount, sector) than
        # block_deal_fetcher.py's NSE-sourced pull. `dealsType` also accepts topDeal/topInsider --
        # only topInvestor promoted here since Insider overlaps tickertape_deals' own insider
        # rows and topDeal overlaps this same feed's own default (action=buy, no dealsType).
        enabled=True,
        parser_ready=True,
    ),
    EndpointDefinition(
        name="investsights_investors_list",
        url_template="https://investsights.in/api/v2/investors/?only_superstars=true&sort_by=total_stocks_held&page=0&limit=60",
        scope="market",
        required_ids=(),
        source="curated_extra",
        provider="InvestSights",
        category="Ownership & Institutional Holdings",
        # A snapshot of the superstar-investor directory itself (aggregate stats per investor,
        # not per-stock activity) -- archived raw for a future "Superstar Investors" leaderboard
        # UI. The per-stock signal is investsights_investor_activity_fetcher.py, not this.
        enabled=True,
        parser_ready=True,
    ),
    EndpointDefinition(
        name="investsights_concall_recent",
        url_template="https://investsights.in/api/v2/concall/recent?limit=20",
        scope="market",
        required_ids=(),
        source="curated_extra",
        provider="InvestSights",
        category="News, Filings & AI Sentiment",
        # AI-generated per-company earnings-call tone_assessment + key_takeaway -- the
        # "unstructured-text LLM edge" opportunity the 2026-07-30/31 quant-strategy audit
        # flagged (bounded, timestamped component score, never a free-floating verdict), already
        # built by a third party rather than needing an in-house concall-NLP pipeline.
        enabled=True,
        parser_ready=True,
    ),
    EndpointDefinition(
        name="investsights_sector_rrg",
        url_template="https://investsights.in/api/v2/market/sector-rrg?weeks=12",
        scope="market",
        required_ids=(),
        source="curated_extra",
        provider="InvestSights",
        category="General Market Metadata",
        # A genuine Relative Rotation Graph (rs_ratio/rs_momentum/quadrant: Leading/Weakening/
        # Lagging/Improving) -- a distinct, recognizable framework from this platform's own
        # cross-sectional relative_strength.py ranking. No RRG visualization exists anywhere in
        # this frontend today.
        enabled=True,
        parser_ready=True,
    ),
    EndpointDefinition(
        name="investsights_sector_correlation",
        url_template="https://investsights.in/api/v2/market/sector-correlation?period=60",
        scope="market",
        required_ids=(),
        source="curated_extra",
        provider="InvestSights",
        category="General Market Metadata",
        # A real sector x sector correlation matrix, with explicit diversifier/redundant-pair
        # lists -- the "fuller fix" unified_ranker.py's MAX_SECTOR_EXPOSURE cap (added
        # 2026-07-30 as a first-order approximation with no covariance term) was explicitly
        # flagged as needing.
        enabled=True,
        parser_ready=True,
    ),
    *EQUISENSE_ENDPOINTS,
    *CMOTS_ENDPOINTS,
)


def ensure_endpoint_registry_schema(cur) -> None:
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS ai_endpoint_registry (
            endpoint_name TEXT PRIMARY KEY,
            source TEXT NOT NULL,
            raw_id TEXT,
            provider TEXT,
            category TEXT,
            scope TEXT NOT NULL,
            http_method TEXT NOT NULL,
            data_format TEXT NOT NULL,
            url_template TEXT NOT NULL,
            required_ids_json TEXT NOT NULL,
            feature_targets_json TEXT NOT NULL,
            enabled INTEGER NOT NULL DEFAULT 0,
            parser_ready INTEGER NOT NULL DEFAULT 0,
            validation_status TEXT NOT NULL,
            validation_errors_json TEXT NOT NULL,
            updated_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
        """
    )


def sync_registry_to_db(cur, entries: list[EndpointDefinition]) -> int:
    ensure_endpoint_registry_schema(cur)
    cur.execute(
        "DELETE FROM ai_endpoint_registry WHERE source IN (?, ?)",
        ("curated_extra", "ai_memory"),
    )
    now = datetime.now().isoformat()
    for entry in entries:
        cur.execute(
            """
            INSERT INTO ai_endpoint_registry (
                endpoint_name, source, raw_id, provider, category, scope,
                http_method, data_format, url_template, required_ids_json,
                feature_targets_json, enabled, parser_ready, validation_status,
                validation_errors_json, updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                entry.name,
                entry.source,
                entry.raw_id,
                entry.provider,
                entry.category,
                entry.scope,
                entry.http_method,
                entry.data_format,
                entry.url_template,
                entry.required_ids_json(),
                entry.feature_targets_json(),
                1 if entry.enabled else 0,
                1 if entry.parser_ready else 0,
                entry.validation_status,
                entry.validation_errors_json(),
                now,
            ),
        )
    return len(entries)


def load_endpoint_registry(
    memory_path: str | os.PathLike[str] | None = None,
    reference_path: str | os.PathLike[str] | list[str | os.PathLike[str]] | None = None,
) -> list[EndpointDefinition]:
    entries = list(CURATED_EXTRA_ENDPOINTS)
    reference_index = load_reference_value_index(reference_path)
    entries.extend(load_ai_memory_endpoints(memory_path or DEFAULT_MEMORY_PATH, reference_index))
    return entries


def load_ai_memory_endpoints(
    path: str | os.PathLike[str],
    reference_index: ReferenceValueIndex | None = None,
) -> list[EndpointDefinition]:
    memory_path = Path(path)
    if not memory_path.exists():
        return [
            EndpointDefinition(
                name="ai_memory_catalog_missing",
                url_template=str(memory_path),
                scope="unknown",
                required_ids=(),
                source="ai_memory",
                provider="unknown",
                category="unknown",
                enabled=False,
                parser_ready=False,
                validation_status="invalid",
                validation_errors=("memory_file_missing",),
            )
        ]

    try:
        records = json.loads(memory_path.read_text(encoding="utf-8"))
    except Exception as exc:
        return [
            EndpointDefinition(
                name="ai_memory_catalog_unreadable",
                url_template=str(memory_path),
                scope="unknown",
                required_ids=(),
                source="ai_memory",
                provider="unknown",
                category="unknown",
                enabled=False,
                parser_ready=False,
                validation_status="invalid",
                validation_errors=(f"memory_file_unreadable:{type(exc).__name__}",),
            )
        ]

    if not isinstance(records, list):
        return [
            EndpointDefinition(
                name="ai_memory_catalog_invalid_shape",
                url_template=str(memory_path),
                scope="unknown",
                required_ids=(),
                source="ai_memory",
                provider="unknown",
                category="unknown",
                enabled=False,
                parser_ready=False,
                validation_status="invalid",
                validation_errors=("memory_file_not_list",),
            )
        ]

    return [
        validate_ai_memory_record(record, idx, reference_index)
        for idx, record in enumerate(records, start=1)
    ]


def load_reference_value_index(path: str | os.PathLike[str] | None = None) -> ReferenceValueIndex:
    index = ReferenceValueIndex()
    for reference_path in _reference_paths(path):
        if not reference_path.exists():
            continue
        for url, provider in _read_reference_urls(reference_path):
            index.add_url(url, provider)
    return index


def validate_ai_memory_record(
    record: dict[str, Any],
    ordinal: int,
    reference_index: ReferenceValueIndex | None = None,
) -> EndpointDefinition:
    if not isinstance(record, dict):
        return EndpointDefinition(
            name=f"ai_memory_row_{ordinal:04d}",
            url_template="",
            scope="unknown",
            required_ids=(),
            source="ai_memory",
            provider="unknown",
            category="unknown",
            enabled=False,
            parser_ready=False,
            validation_status="invalid",
            validation_errors=("row_not_object",),
        )

    raw_id = str(record.get("id") or f"ROW-{ordinal:04d}")
    provider = str(record.get("provider") or "unknown")
    category = str(record.get("category") or "unknown")
    method = str(record.get("http_method") or "GET").upper()
    data_format = str(record.get("data_format") or "JSON").upper()
    url = str(record.get("url") or "")
    errors: list[str] = []

    if not raw_id:
        errors.append("missing_id")
    if method != "GET":
        errors.append("unsupported_method")
    if data_format not in {"JSON", "TEXT"}:
        errors.append("unsupported_data_format")

    template_url, required_ids, url_errors = _template_memory_url(url, provider, reference_index)
    errors.extend(url_errors)
    scope = "stock" if required_ids else "market"

    status = "invalid" if errors else "valid"
    return EndpointDefinition(
        name=f"ai_memory_{raw_id}",
        url_template=template_url,
        scope=scope,
        required_ids=tuple(sorted(required_ids)),
        source="ai_memory",
        provider=provider,
        category=category,
        http_method=method,
        data_format=data_format,
        feature_targets=tuple(str(x) for x in record.get("harmonizedFields") or []),
        raw_id=raw_id,
        enabled=False,
        parser_ready=False,
        validation_status=status,
        validation_errors=tuple(sorted(set(errors))),
    )


def get_fetchable_endpoints(
    entries: list[EndpointDefinition],
    include_unparsed_memory: bool = False,
) -> tuple[list[EndpointDefinition], list[EndpointDefinition]]:
    fetchable = []
    for entry in entries:
        can_fetch = entry.enabled and entry.validation_status == "valid"
        if entry.source == "ai_memory" and include_unparsed_memory:
            can_fetch = entry.validation_status == "valid"
        if not can_fetch:
            continue
        if not entry.parser_ready and not include_unparsed_memory:
            continue
        fetchable.append(entry)
    stock = [e for e in fetchable if e.scope == "stock"]
    market = [e for e in fetchable if e.scope == "market"]
    return stock, market


def render_endpoint_url(endpoint: EndpointDefinition, stock: dict[str, Any] | None = None) -> str | None:
    values = stock or {}
    missing = [field for field in endpoint.required_ids if not values.get(field)]
    if missing:
        return None
    try:
        return endpoint.url_template.format(**values)
    except KeyError:
        return None


def registry_summary(entries: list[EndpointDefinition]) -> dict[str, int]:
    return {
        "total": len(entries),
        "curated": sum(1 for e in entries if e.source == "curated_extra"),
        "ai_memory": sum(1 for e in entries if e.source == "ai_memory"),
        "valid": sum(1 for e in entries if e.validation_status == "valid"),
        "fetchable": sum(1 for e in entries if e.enabled and e.parser_ready and e.validation_status == "valid"),
    }


def _template_memory_url(
    url: str,
    provider: str | None = None,
    reference_index: ReferenceValueIndex | None = None,
) -> tuple[str, set[str], list[str]]:
    errors: list[str] = []
    required_ids: set[str] = set()
    parsed = urlsplit(url)
    if parsed.scheme not in {"http", "https"}:
        errors.append("invalid_scheme")
    if not parsed.netloc:
        errors.append("missing_host")

    endpoint_sample_values = reference_index.sample_query_values(provider, url) if reference_index else {}
    query_parts = []
    for key, value in parse_qsl(parsed.query, keep_blank_values=True):
        normalized_value = value.strip()
        field = STOCK_FIELD_PARAMS.get(key)
        if field and normalized_value:
            normalized_value = "{" + field + "}"
            required_ids.add(field)
        elif normalized_value.lower() == "default":
            sample_value = endpoint_sample_values.get(key)
            if sample_value is None and reference_index:
                sample_value = reference_index.sample_value(provider, url, key)
            if sample_value is not None:
                normalized_value = sample_value
            else:
                errors.append("default_placeholder")
        query_parts.append((_quote_query_part(key), _quote_query_part(normalized_value)))

    query = "&".join(f"{key}={value}" for key, value in query_parts)
    return urlunsplit((parsed.scheme, parsed.netloc, parsed.path, query, parsed.fragment)), required_ids, errors


def _only_value(counter: Counter[str] | None) -> str | None:
    if not counter or len(counter) != 1:
        return None
    return next(iter(counter))


def _reference_paths(
    path: str | os.PathLike[str] | list[str | os.PathLike[str]] | None,
) -> list[Path]:
    if path is None:
        return list(DEFAULT_REFERENCE_PATHS)
    if isinstance(path, (list, tuple)):
        return [Path(p) for p in path if p]
    text = str(path)
    if not text:
        return list(DEFAULT_REFERENCE_PATHS)
    return [Path(part) for part in text.split(os.pathsep) if part]


def _read_reference_urls(path: Path) -> list[tuple[str, str | None]]:
    text = path.read_text(encoding="utf-8")
    if path.suffix.lower() == ".json" or text.lstrip().startswith("["):
        try:
            records = json.loads(text)
        except Exception:
            return []
        if not isinstance(records, list):
            return []
        urls: list[tuple[str, str | None]] = []
        for record in records:
            if isinstance(record, dict) and isinstance(record.get("url"), str):
                urls.append((record["url"], str(record.get("provider") or "")))
            elif isinstance(record, str):
                urls.append((record, None))
        return urls

    urls = []
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        urls.append((stripped, None))
    return urls


def _normalize_path(path: str) -> str:
    return "/" + "/".join(part for part in path.lower().split("/") if part)


def _path_name(path: str) -> str:
    normalized = _normalize_path(path)
    if normalized == "/":
        return "/"
    return normalized.rsplit("/", 1)[-1]


def _provider_key(provider: str | None) -> str:
    return (provider or "").strip().lower()


def _quote_query_part(value: str) -> str:
    return quote(value, safe="{}:,/;")
