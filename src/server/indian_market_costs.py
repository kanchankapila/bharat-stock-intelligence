"""Indian Equity & Derivatives Transaction Cost Model."""
from __future__ import annotations
import math
from typing import Literal

STT_RATES = {
    ("equity", "delivery"): 0.001,
    ("equity", "intraday"): 0.00025,
    # Finance Act 2026, effective 2026-04-01. Futures/options STT is charged on
    # the sell leg only; round_trip_cost_bps accounts for the taxable-leg count.
    ("futures", "intraday"): 0.0005,
    ("options", "intraday"): 0.0015,
}
# NSE circular FA/73061, effective 2026-03-01: transaction charge + IPFT outflow
# per side (cash Rs307/crore, futures Rs183/crore, options Rs3,553/crore premium).
EXCHANGE_TXN_CHARGES = {
    "equity": 0.0000307,
    "futures": 0.0000183,
    "options": 0.0003553,
}
SEBI_TURNOVER_FEE = 0.000001
GST_RATE = 0.18
STAMP_DUTY_RATES = {
    ("equity", "delivery"): 0.00015,
    ("equity", "intraday"): 0.00003,
    ("futures", "intraday"): 0.00002,
    ("options", "intraday"): 0.00003,
}
BROKERAGE_RATES = {
    ("equity", "delivery"): 0.0,
    ("equity", "intraday"): 0.0002,
    ("futures", "intraday"): 0.0002,
    ("options", "intraday"): 0.0002,
}
SLIPPAGE_BASE_BPS = {
    "largecap": 0.0002,
    "midcap": 0.0005,
    "smallcap": 0.0010,
    "microcap": 0.0025,
}
# AF-20261203-12. Flat depository fee per stock per sell day of a delivery sale (CDSL plus broker plus GST;
# Zerodha Rs 15.34). Brokers charge roughly Rs 13-20.
DP_CHARGE_PER_SALE_RS = 15.34
# One-way slippage never below the median quoted half-spread for the stock's 20-day turnover band (decimal).
# Above Rs 10 cr: 218 futures stocks, 11,140 stored books over 18 sessions (research/out/spread-20261229, 2026-12-29).
# ponytail: below Rs 10 cr it is still one afternoon, 30 names a band (research/out/cost-review-20261203); no store covers them.
HALF_SPREAD_FLOOR_BY_ADT = (  # (turnover below Rs, floor)
    (1e7, 0.00339), (1e8, 0.00047), (5e8, 0.00025), (2.5e9, 0.00018), (math.inf, 0.00012))
MARKET_CAP_TIERS = [
    (20000, "largecap"),
    (5000, "midcap"),
    (1000, "smallcap"),
    (0, "microcap"),
]


def round_to_tick(price):
    """Nearest price NSE accepts for a share (circular CMTR67133, since 2025-04-15). atrBarriers.roundToTick is the twin."""
    tick = next((t for top, t in ((250, 0.01), (1000, 0.05), (5000, 0.10), (10000, 0.50), (20000, 1.0)) if price < top), 5.0)
    return round(int(price / tick + 0.5 + 1e-9) * tick, 2)


def equity_trade_type_for_timeframe(timeframe) -> Literal["intraday", "delivery"]:
    """Map a recommendation horizon to the cash-market settlement whose charges apply.

    Only a same-session square-off avoids delivery. Unknown/missing horizons use delivery,
    the conservative cost assumption; treating a multi-session SWING/POSITIONAL plan as
    intraday materially understates STT.
    """
    return "intraday" if str(timeframe or "").strip().upper() == "INTRADAY" else "delivery"

def _market_cap_tier(market_cap_cr):
    if market_cap_cr is None or not math.isfinite(market_cap_cr) or market_cap_cr <= 0:
        return "midcap"
    for threshold, tier in MARKET_CAP_TIERS:
        if market_cap_cr >= threshold:
            return tier
    return "microcap"


MAX_PARTICIPATION = 0.25  # share of average daily turnover a position may take


def participation_from_adt(adt, notional: float = 1_000_000.0) -> float:
    """Share of average daily turnover a `notional` order takes, capped. No turnover means
    illiquid, so it takes the cap (AF-20261117-09: both cost maps returned the liquid 1%)."""
    if not adt or adt <= 0:
        return MAX_PARTICIPATION
    return min(notional / adt, MAX_PARTICIPATION)


def estimate_slippage_bps(participation_rate=0.01, market_cap_cr=None, volatility_pct=None, adt=None):
    tier = _market_cap_tier(market_cap_cr)
    base = SLIPPAGE_BASE_BPS[tier]
    participation_mult = math.sqrt(max(participation_rate, 0.0001) / 0.01)
    vol_mult = 1.0
    if volatility_pct is not None and volatility_pct > 0 and math.isfinite(volatility_pct):
        vol_mult = max(0.5, min(3.0, volatility_pct / 2.0))
    slip = base * participation_mult * vol_mult
    if adt is not None and math.isfinite(adt) and adt >= 0:
        floor = next((f for limit, f in HALF_SPREAD_FLOOR_BY_ADT if adt < limit), 0.0)
        slip = max(slip, floor)
    return slip


def round_trip_cost_bps(
    notional=1_000_000.0,
    asset_class="equity",
    trade_type="intraday",
    participation_rate=0.01,
    market_cap_cr=None,
    volatility_pct=None,
    include_slippage=True,
    adt=None,
):
    """Return the round-trip cost as a decimal fraction (0.002 == 20 bps).

    The historical function name is retained for callers, but the return value is not a
    bps integer. STT is applied to the legally taxable legs: both legs for delivery equity,
    the sell leg only for intraday equity and derivatives.
    """
    key = (asset_class, trade_type)
    stt_rate = STT_RATES.get(key, 0.001)
    exchange_rate = EXCHANGE_TXN_CHARGES.get(asset_class, EXCHANGE_TXN_CHARGES["equity"])
    sebi_rate = SEBI_TURNOVER_FEE
    brokerage_rate = BROKERAGE_RATES.get(key, 0.0)
    stamp_rate = STAMP_DUTY_RATES.get(key, 0.0)
    gst_rate = GST_RATE * (brokerage_rate + exchange_rate)
    per_leg_non_stt = exchange_rate + sebi_rate + gst_rate + brokerage_rate
    stt_legs = 2 if key == ("equity", "delivery") else 1
    round_trip_explicit = stt_legs * stt_rate + 2 * per_leg_non_stt + stamp_rate
    if key == ("equity", "delivery") and notional and notional > 0:
        round_trip_explicit += DP_CHARGE_PER_SALE_RS / notional
    if include_slippage:
        one_way_slippage = estimate_slippage_bps(
            participation_rate=participation_rate,
            market_cap_cr=market_cap_cr,
            volatility_pct=volatility_pct,
            adt=adt,
        )
        round_trip_slippage = 2 * one_way_slippage
    else:
        round_trip_slippage = 0.0
    return round_trip_explicit + round_trip_slippage


def cost_adjusted_return(gross_return_pct, round_trip_cost_pct, holding_period_days=1):
    return gross_return_pct - (round_trip_cost_pct * 100)


def minimum_edge_required(round_trip_cost_pct, hit_rate=0.50, avg_win_loss_ratio=1.5):
    """Average winning move (%) at which expectancy equals the cost; inf when no size of win can."""
    expectancy_per_win = hit_rate - (1 - hit_rate) / avg_win_loss_ratio
    if not 0 < hit_rate < 1 or expectancy_per_win <= 0:
        return float("inf")
    return (round_trip_cost_pct * 100) / expectancy_per_win


def cost_table(asset_class="equity", trade_type="intraday"):
    key = (asset_class, trade_type)
    stt = STT_RATES.get(key, 0.001)
    exchange = EXCHANGE_TXN_CHARGES.get(asset_class, EXCHANGE_TXN_CHARGES["equity"])
    sebi = SEBI_TURNOVER_FEE
    brokerage = BROKERAGE_RATES.get(key, 0.0)
    stamp = STAMP_DUTY_RATES.get(key, 0.0)
    gst = GST_RATE * (brokerage + exchange)
    per_leg_non_stt = exchange + sebi + gst + brokerage
    stt_legs = 2 if key == ("equity", "delivery") else 1
    round_trip = stt_legs * stt + 2 * per_leg_non_stt + stamp
    per_leg = stt + per_leg_non_stt
    return {
        "stt_bps": stt * 10000,
        "exchange_bps": exchange * 10000,
        "sebi_bps": sebi * 10000,
        "gst_bps": gst * 10000,
        "brokerage_bps": brokerage * 10000,
        "stamp_duty_bps": stamp * 10000,
        "total_explicit_per_leg_bps": per_leg * 10000,
        "total_explicit_round_trip_bps": round_trip * 10000,
    }
