"""Refuse a vendor's answer before it is stored: too old for what the stock did, or impossible.

Used by a per-stock downloader between parsing an answer and its first write, so one refusal skips every table the
answer feeds and the stored row stays. Wired into mc_pricefeed_fetcher.py (AF-20270102-09); a refusal leaves no row
for the session, which the `mc-pricefeed-daily-coverage` data-quality check reports in the nightly message.
"""
from datetime import date


def last_traded_sessions(con, today: str) -> dict[str, date]:
    """Each stock's last session in the exchange's own closing file, up to `today`. A stock that is absent never traded
    there, or the file has not arrived, so there is nothing to judge its answer against."""
    rows = con.execute(
        "SELECT symbol, MAX(date) FROM nse_universe_history WHERE date <= CAST(? AS date) GROUP BY symbol",
        (today,)).fetchall()
    return {r[0]: as_day(r[1]) for r in rows}


def as_day(value) -> date | None:
    try:
        return date.fromisoformat(str(value)[:10])
    except ValueError:
        return None


def another_company(symbol: str, isin: str | None, answer_symbol, answer_isin) -> str | None:
    """Why the answer is about another company, or None. The first seven characters of an ISIN are the issuer's and survive a
    split or a renaming; a blank on either side is not evidence of a fault."""
    if isin and answer_isin and answer_symbol != symbol and str(answer_isin)[:7] != isin[:7]:
        return f"is {answer_symbol or answer_isin}"
    return None


def refusal(answer_date, last_traded: date | None, *, price: float | None = None,
            volume: float | None = None) -> str | None:
    """Why this answer must not be stored, or None. Age is judged against the stock's own last trade, not today: an
    untraded stock's old answer is right. An unknown date on either side is not evidence of a fault."""
    if price is not None and price <= 0:
        return f"price {price}"
    if volume is not None and volume < 0:
        return f"volume {volume}"
    answered = as_day(answer_date)
    if answered and last_traded and answered < last_traded:
        return f"dated {answered}, traded {last_traded}"
    return None
